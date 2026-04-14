import logging
import time
import re
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import create_widget_session_token, decode_widget_session_token
from app.models.client import Client
from app.models.conversation import Conversation, Message
from app.models.booking_session import BookingSession
from app.models.enums import ConversationStatus, MessageSenderType, BookingOfferedBy
from app.models.tenant import Tenant, Clinic
from app.core.pubsub import publish, inbox_channel
from app.modules.analytics.service import emit_event
from app.schemas.client import ClientCreate
from app.modules.client.service import create_client
from app.modules.conversation.service import (
    create_conversation,
    create_message,
    get_conversation_by_client_channel,
)
from app.modules.tenant.service import (
    get_tenant,
    get_tenant_by_slug,
    list_branches,
    list_doctors,
    list_services,
    list_service_availability,
    get_required_previous_services_for_service,
    get_first_scenario_containing_service,
    client_has_service_completed_or_scheduled,
)
from app.modules.ai.service import classify_message, widget_agent_reply, record_ai_run
from app.core.ai_mutation_policy import normalize_ai_mutations_policy
from app.modules.ai_mutations.service import handle_ai_mutation_flow
from app.modules.ai.guardrails import apply_guardrails
from app.core.exceptions import ConflictError
from app.modules.scheduling.service import create_appointment, get_available_slots
from app.modules.booking_session.service import (
    get_active_booking_session,
)
from app.modules.booking_flow.service import (
    create_appointment_from_booking_session,
    offer_slots_and_save_context,
    parse_slot_confirmation,
)
from app.modules.ai.context import build_ai_context
from app.core.audit import log as audit_log
from app.schemas.conversation import MessageCreate
from app.schemas.scheduling import AppointmentCreate

_logger = logging.getLogger(__name__)

WIDGET_CHANNEL = "web_widget"
DEFAULT_WELCOME = "Здравствуйте! Чем могу помочь?"


def _parse_slot_confirmation(text: str, max_index: int) -> int | None:
    """Return 0-based slot index if user confirmed, else None. max_index is number of slots (1-based count)."""
    import re
    t = (text or "").strip().lower()
    if not t:
        return None
    if t in ("да", "подтверждаю", "подтверждаем", "ок", "окей", "первый", "1"):
        return 0
    if t in ("второй", "2"):
        return 1 if max_index >= 2 else 0
    if t in ("третий", "3"):
        return 2 if max_index >= 3 else 0
    if t in ("четвёртый", "четвертый", "4"):
        return 3 if max_index >= 4 else 0
    if t in ("пятый", "5"):
        return 4 if max_index >= 5 else 0
    if t.isdigit():
        idx = int(t)
        if 1 <= idx <= max_index:
            return idx - 1
    # "5) 23.03.2026 11:00" or "5. 09:00" — leading number
    match = re.match(r"^(\d+)[)\s.\-]", t) or re.match(r"^(\d+)\s", t) or re.match(r"^(\d+)$", t)
    if match:
        idx = int(match.group(1))
        if 1 <= idx <= max_index:
            return idx - 1
    return None


def _looks_like_new_date_request(text: str) -> bool:
    t = (text or "").strip().lower()
    if not t:
        return False
    if any(k in t for k in ("сегодня", "завтра", "послезавтра")):
        return True
    if re.search(r"\d{1,2}:\d{2}", t):
        return True
    if re.search(r"\d{1,2}\.\d{1,2}(?:\.\d{4})?", t):
        return True
    return any(k in t for k in ("апрел", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек", "январ", "фев", "март"))


async def _offer_slots_and_save_context(
    db: AsyncSession,
    conv: Conversation,
    tenant_id: uuid.UUID,
    client_id: uuid.UUID,
    source_message_id: uuid.UUID | None = None,
) -> tuple[str | None, list]:
    """Get first valid combo from service_availability, respecting booking scenarios.
    Creates a BookingSession (slots_offered) with slots; does not use conv.booking_context.
    Returns (reply_text, slots).
    """
    availability = await list_service_availability(db, tenant_id)
    if not availability:
        return "К сожалению, запись пока недоступна. Оставьте контакт — мы перезвоним.", []
    first = availability[0]
    service_id = first.service_id
    doctor_id = first.doctor_id
    branch_id = first.branch_id
    prefix_message: str | None = None

    required_previous = await get_required_previous_services_for_service(db, tenant_id, service_id)
    first_missing_service_id: uuid.UUID | None = None
    if required_previous:
        for prev_sid, _ in required_previous:
            has = await client_has_service_completed_or_scheduled(db, tenant_id, client_id, prev_sid)
            if not has:
                first_missing_service_id = prev_sid
                break
    if first_missing_service_id is not None:
        combo_for_missing = next(
            (a for a in availability if a.service_id == first_missing_service_id),
            None,
        )
        if combo_for_missing:
            service_id = combo_for_missing.service_id
            doctor_id = combo_for_missing.doctor_id
            branch_id = combo_for_missing.branch_id
            services = await list_services(db, tenant_id)
            service_name = next((s.name for s in services if s.id == first_missing_service_id), "консультация")
            prefix_message = f"Сначала нужна {service_name}. "

    from_dt = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    to_dt = from_dt + timedelta(days=7)
    slots = await get_available_slots(
        db,
        tenant_id=tenant_id,
        doctor_id=doctor_id,
        branch_id=branch_id,
        service_id=service_id,
        from_date=from_dt,
        to_date=to_dt,
    )
    slots = slots[:5]
    if not slots:
        return "К сожалению, свободных слотов на ближайшие дни нет. Оставьте контакт — мы перезвоним и подберём время.", []
    scenario_id = await get_first_scenario_containing_service(db, tenant_id, service_id)
    await create_booking_session(
        db,
        tenant_id=tenant_id,
        conversation_id=conv.id,
        client_id=client_id,
        service_id=service_id,
        slots=slots,
        source_message_id=source_message_id,
        scenario_id=scenario_id,
        offered_by=BookingOfferedBy.AI,
    )
    await db.flush()
    await emit_event(db, tenant_id, "slot_offered", "conversation", conv.id, {"slots_count": len(slots)})
    await audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        action="slot_offered",
        entity_type="conversation",
        entity_id=conv.id,
        new_value={"slots_count": len(slots), "service_id": str(service_id), "doctor_id": str(doctor_id), "branch_id": str(branch_id)},
        ip_address=None,
    )
    lines = [prefix_message] if prefix_message else []
    lines.append("Могу предложить слоты:")
    for i, s in enumerate(slots, 1):
        lines.append(f"{i}) {s.start_at.strftime('%d.%m.%Y %H:%M')}")
    lines.append("Подтвердите номер (1–" + str(len(slots)) + ") или напишите «подтверждаю» для первого.")
    return "\n".join(lines), slots


async def _create_appointment_from_booking_session(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    client_id: uuid.UUID,
    idempotency_key: str,
    session: BookingSession,
    slot_rank: int,
) -> bool:
    """Create one appointment from BookingSession slot at given 0-based rank. Returns True if created."""
    slot = get_slot_by_rank(session, slot_rank)
    if not slot:
        return False
    start_at = slot.start_at
    if start_at.tzinfo:
        start_at = start_at.replace(tzinfo=None)
    try:
        data = AppointmentCreate(
            client_id=client_id,
            doctor_id=slot.doctor_id,
            branch_id=slot.branch_id,
            service_id=slot.service_id,
            start_at=start_at,
            scenario_id=session.scenario_id,
            idempotency_key=idempotency_key,
            source="web_widget",
        )
        await create_appointment(db, tenant_id, user_id=None, data=data)
        await mark_session_appointment_created(db, session)
        return True
    except ConflictError:
        return False
    except Exception:
        _logger.exception("widget: create_appointment_from_session_slot failed")
        return False


def _set_rls_tenant_sql(tenant_id: uuid.UUID) -> str:
    """SET LOCAL does not accept bound parameters in PostgreSQL; use literal."""
    tid_str = str(tenant_id)
    return f"SET LOCAL app.current_tenant_id = '{tid_str}'"


async def _set_rls_tenant(db: AsyncSession, tenant_id: uuid.UUID) -> None:
    await db.execute(text(_set_rls_tenant_sql(tenant_id)))


async def widget_init(db: AsyncSession, tenant_slug: str, session_token: str | None = None) -> dict:
    tenant = await get_tenant_by_slug(db, tenant_slug)
    if not tenant:
        return None
    await _set_rls_tenant(db, tenant.id)
    clinic_name = tenant.name
    welcome_message = DEFAULT_WELCOME
    clinics = await _get_first_clinic(db, tenant.id)
    if clinics:
        clinic_name = clinics.name
    if tenant.settings and isinstance(tenant.settings, dict):
        welcome_message = tenant.settings.get("widget_welcome_message") or welcome_message

    # Reuse existing session if valid token provided and tenant matches
    if session_token:
        parsed = _parse_session_token(session_token)
        if parsed:
            client_id, token_tenant_id = parsed
            if token_tenant_id == tenant.id:
                r = await db.execute(
                    select(Client).where(
                        Client.id == client_id,
                        Client.tenant_id == tenant.id,
                    )
                )
                if r.scalar_one_or_none():
                    return {
                        "session_token": session_token,
                        "clinic_name": clinic_name,
                        "welcome_message": welcome_message,
                    }
    # New visitor or invalid/expired token: create anonymous client and emit lead
    client = await _get_or_create_anonymous_client(db, tenant.id)
    await emit_event(db, tenant.id, "lead_created", "client", client.id, {"channel": WIDGET_CHANNEL})
    new_session_token = create_widget_session_token(
        client_id=str(client.id),
        tenant_id=str(tenant.id),
    )
    return {
        "session_token": new_session_token,
        "clinic_name": clinic_name,
        "welcome_message": welcome_message,
    }


async def _get_first_clinic(db: AsyncSession, tenant_id: uuid.UUID) -> Clinic | None:
    r = await db.execute(
        select(Clinic).where(Clinic.tenant_id == tenant_id).limit(1)
    )
    return r.scalar_one_or_none()


async def _get_or_create_anonymous_client(db: AsyncSession, tenant_id: uuid.UUID) -> Client:
    data = ClientCreate(
        full_name=None,
        phone=None,
        email=None,
        source_channel=WIDGET_CHANNEL,
    )
    return await create_client(db, tenant_id, data)


def _parse_session_token(session_token: str) -> tuple[uuid.UUID, uuid.UUID] | None:
    payload = decode_widget_session_token(session_token)
    if not payload:
        return None
    cid = payload.get("client_id")
    tid = payload.get("tenant_id")
    if not cid or not tid:
        return None
    try:
        return uuid.UUID(cid), uuid.UUID(tid)
    except (ValueError, TypeError):
        return None


async def widget_get_messages(db: AsyncSession, session_token: str) -> list[dict] | None:
    parsed = _parse_session_token(session_token)
    if not parsed:
        return None
    client_id, tenant_id = parsed
    await _set_rls_tenant(db, tenant_id)
    conv = await get_conversation_by_client_channel(db, tenant_id, client_id, WIDGET_CHANNEL)
    if not conv:
        return []
    out = []
    for m in conv.messages:
        out.append({
            "id": m.id,
            "conversation_id": m.conversation_id,
            "sender_type": m.sender_type.value,
            "text": m.text,
            "created_at": m.created_at,
        })
    return out


async def widget_get_status(db: AsyncSession, session_token: str) -> dict | None:
    parsed = _parse_session_token(session_token)
    if not parsed:
        return None
    client_id, tenant_id = parsed
    await _set_rls_tenant(db, tenant_id)
    conv = await get_conversation_by_client_channel(db, tenant_id, client_id, WIDGET_CHANNEL)
    if not conv:
        return {"status": "ai", "typing": False}
    if conv.status == ConversationStatus.ESCALATED or conv.assigned_user_id:
        status = "human"
    else:
        status = "ai"
    return {"status": status, "typing": False}


async def widget_transcribe_audio(
    db: AsyncSession,
    session_token: str,
    file_bytes: bytes,
    filename: str,
    content_type: str | None,
    language: str | None = None,
) -> str | None:
    """Validates widget session then runs OpenAI STT. Returns None if session invalid."""
    if not _parse_session_token(session_token):
        return None
    from app.modules.transcription.service import transcribe_audio

    return await transcribe_audio(file_bytes, filename, content_type, language)


async def widget_send_message(
    db: AsyncSession,
    session_token: str,
    text: str,
) -> dict | None:
    parsed = _parse_session_token(session_token)
    if not parsed:
        return None
    client_id, tenant_id = parsed
    await _set_rls_tenant(db, tenant_id)
    conv = await get_conversation_by_client_channel(db, tenant_id, client_id, WIDGET_CHANNEL)
    if not conv:
        conv = await create_conversation(db, tenant_id, client_id, WIDGET_CHANNEL)
        await emit_event(db, tenant_id, "conversation_created", "conversation", conv.id, {"channel": WIDGET_CHANNEL})
    await emit_event(db, tenant_id, "message_received", "message", None, {"conversation_id": str(conv.id)})
    msg_create = MessageCreate(text=text)
    client_msg = await create_message(
        db,
        tenant_id=tenant_id,
        conversation_id=conv.id,
        data=msg_create,
        sender_type=MessageSenderType.CLIENT,
        sender_id=client_id,
    )
    await db.flush()
    publish(
        inbox_channel(str(tenant_id)),
        {"type": "new_message", "conversation_id": str(conv.id), "client_id": str(client_id)},
    )
    ai_response = None
    status = "ai"
    tenant_context = await build_ai_context(db, tenant_id, include_catalog=True, include_kb=True, kb_limit=10)
    t0 = time.perf_counter()
    classification = await classify_message(text, tenant_context=tenant_context or None)
    classification = apply_guardrails(classification)
    latency_ms = int((time.perf_counter() - t0) * 1000)
    await record_ai_run(
        db,
        tenant_id=tenant_id,
        conversation_id=conv.id,
        task_type="classify",
        input_payload={"text": text},
        output_payload=classification.model_dump() if hasattr(classification, "model_dump") else {},
        confidence_score=classification.confidence,
        escalated_to_human=classification.escalation_required,
        latency_ms=latency_ms,
    )
    if classification.escalation_required:
        conv.status = ConversationStatus.ESCALATED
        await db.flush()
        status = "escalated"
        await emit_event(db, tenant_id, "conversation_escalated", "conversation", conv.id, None)
    else:
        r = await db.execute(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at.asc())
        )
        all_msgs = list(r.scalars().all())
        last_n = all_msgs[-24:] if len(all_msgs) > 24 else all_msgs
        chat_messages = [
            {"role": "user" if m.sender_type == MessageSenderType.CLIENT else "assistant", "content": m.text or ""}
            for m in last_n
        ]
        turn_instruction: str | None = None
        tenant_row = await get_tenant(db, tenant_id)
        settings = tenant_row.settings if tenant_row and isinstance(tenant_row.settings, dict) else {}
        widget_mutation_policy = normalize_ai_mutations_policy(settings.get("ai_appointments_mutations"))
        active_session = await get_active_booking_session(db, conv.id, tenant_id)
        if not (active_session and active_session.slots):
            mut_reply, mut_handled = await handle_ai_mutation_flow(
                db,
                tenant_id,
                conv,
                client_id,
                text,
                widget_mutation_policy,
                classification.intent,
                classification.confidence,
                WIDGET_CHANNEL,
                client_msg.id,
            )
            if mut_handled:
                await record_ai_run(
                    db,
                    tenant_id=tenant_id,
                    conversation_id=conv.id,
                    task_type="mutation_flow",
                    input_payload={"text": text, "intent": classification.intent},
                    output_payload={"handled": True},
                    confidence_score=classification.confidence,
                    escalated_to_human=False,
                    latency_ms=None,
                )
                await emit_event(db, tenant_id, "ai_reply_sent", "conversation", conv.id, None)
                await create_message(
                    db,
                    tenant_id=tenant_id,
                    conversation_id=conv.id,
                    data=MessageCreate(text=mut_reply),
                    sender_type=MessageSenderType.AI,
                    sender_id=None,
                )
                await db.flush()
                return {
                    "message_id": client_msg.id,
                    "ai_response": mut_reply,
                    "status": status,
                }

        if active_session and active_session.slots:
            slot_index = parse_slot_confirmation(text, len(active_session.slots))
            if slot_index is not None:
                idempotency_key = f"widget:{conv.id}:{client_msg.id}"
                created, booked_start_at = await create_appointment_from_booking_session(
                    db, tenant_id, client_id, idempotency_key, active_session, slot_index, source="web_widget"
                )
                if created:
                    conv.status = ConversationStatus.SCHEDULED
                await db.flush()
                await emit_event(db, tenant_id, "booking_confirmed", "conversation", conv.id, {"created": created, "slot_index": slot_index})
                await audit_log(
                    db,
                    tenant_id=tenant_id,
                    user_id=None,
                    action="booking_confirmed",
                    entity_type="conversation",
                    entity_id=conv.id,
                    new_value={"created": created, "slot_index": slot_index, "client_id": str(client_id)},
                    ip_address=None,
                )
                if created:
                    ai_response = (
                        f"Готово! Записал(а) вас на {booked_start_at.strftime('%d.%m.%Y %H:%M')}. "
                        "Если нужно, могу сразу подобрать другое время."
                    )
                else:
                    refreshed_reply, _slots = await offer_slots_and_save_context(
                        db,
                        conv,
                        tenant_id,
                        client_id,
                        preferred_text=None,
                        source_message_id=client_msg.id,
                        offered_by=BookingOfferedBy.AI,
                    )
                    ai_response = "К сожалению, этот слот уже заняли. " + (
                        refreshed_reply or "Выберите, пожалуйста, другой доступный слот."
                    )
            else:
                if _looks_like_new_date_request(text):
                    refreshed_reply, _slots = await offer_slots_and_save_context(
                        db,
                        conv,
                        tenant_id,
                        client_id,
                        preferred_text=text,
                        source_message_id=client_msg.id,
                        offered_by=BookingOfferedBy.AI,
                    )
                    ai_response = refreshed_reply or "Проверил(а) доступность. Выберите, пожалуйста, подходящий слот по номеру."
                else:
                    turn_instruction = f"Клиент должен выбрать слот по номеру (1–{len(active_session.slots)}) или написать «подтверждаю» для первого. Напомни ему одним коротким сообщением."
        elif classification.intent == "booking_request" and classification.confidence >= 0.7:
            reply_text, slots = await offer_slots_and_save_context(
                db,
                conv,
                tenant_id,
                client_id,
                preferred_text=text,
                source_message_id=client_msg.id,
                offered_by=BookingOfferedBy.AI,
            )
            if slots:
                # Slot list must remain deterministic to avoid hallucinated dates/times.
                ai_response = reply_text
            else:
                turn_instruction = "Ответь клиенту по контексту (запись пока недоступна или нужна другая помощь)."
        elif classification.suggested_response and classification.confidence >= 0.7:
            turn_instruction = f"Продолжи диалог естественно. Уместный ответ в духе: «{classification.suggested_response[:200]}». Можешь перефразировать своими словами."
        else:
            turn_instruction = "Продолжи диалог естественно: ответь на сообщение клиента, помоги с записью или информацией о клинике."
        if not ai_response:
            ai_response = await widget_agent_reply(
                chat_messages,
                turn_instruction=turn_instruction,
                tenant_knowledge=tenant_context,
            )
        if not ai_response:
            ai_response = "Уточните, пожалуйста, ваш вопрос — и я постараюсь помочь с записью или информацией о клинике."
        if ai_response is not None:
            await emit_event(db, tenant_id, "ai_reply_sent", "conversation", conv.id, None)
            ai_msg = await create_message(
                db,
                tenant_id=tenant_id,
                conversation_id=conv.id,
                data=MessageCreate(text=ai_response),
                sender_type=MessageSenderType.AI,
                sender_id=None,
            )
            await db.flush()
    return {
        "message_id": client_msg.id,
        "ai_response": ai_response,
        "status": status,
    }
