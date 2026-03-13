import time
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import create_widget_session_token, decode_widget_session_token
from app.models.client import Client
from app.models.conversation import Conversation, Message
from app.models.enums import ConversationStatus, MessageSenderType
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
from app.modules.tenant.service import get_tenant_by_slug, list_branches, list_doctors, list_services, list_service_availability
from app.modules.ai.service import classify_message, record_ai_run
from app.core.exceptions import ConflictError
from app.modules.scheduling.service import create_appointment, get_available_slots
from app.modules.ai.context import build_ai_context
from app.core.audit import log as audit_log
from app.schemas.conversation import MessageCreate
from app.schemas.scheduling import AppointmentCreate

WIDGET_CHANNEL = "web_widget"
DEFAULT_WELCOME = "Здравствуйте! Чем могу помочь?"


def _parse_slot_confirmation(text: str, max_index: int) -> int | None:
    """Return 0-based slot index if user confirmed, else None. max_index is number of slots (1-based count)."""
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
    return None


async def _offer_slots_and_save_context(
    db: AsyncSession,
    conv: Conversation,
    tenant_id: uuid.UUID,
    client_id: uuid.UUID,
) -> tuple[str | None, list]:
    """Get first valid combo from service_availability, fetch up to 5 slots, save to conv.booking_context. Returns (reply_text, slots)."""
    availability = await list_service_availability(db, tenant_id)
    if not availability:
        return "К сожалению, запись пока недоступна. Оставьте контакт — мы перезвоним.", []
    first = availability[0]
    service_id = first.service_id
    doctor_id = first.doctor_id
    branch_id = first.branch_id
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
    slot_dicts = [
        {"start_at": s.start_at.isoformat(), "doctor_id": str(s.doctor_id), "branch_id": str(s.branch_id)}
        for s in slots
    ]
    conv.booking_context = {
        "state": "slots_offered",
        "slots": slot_dicts,
        "service_id": str(service_id),
        "doctor_id": str(doctor_id),
        "branch_id": str(branch_id),
    }
    await db.flush()
    await emit_event(db, tenant_id, "booking_slots_offered", "conversation", conv.id, {"slots_count": len(slots)})
    await audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        action="booking_slots_offered",
        entity_type="conversation",
        entity_id=conv.id,
        new_value={"slots_count": len(slots), "service_id": str(service_id), "doctor_id": str(doctor_id), "branch_id": str(branch_id)},
        ip_address=None,
    )
    lines = ["Могу предложить слоты:"]
    for i, s in enumerate(slots, 1):
        lines.append(f"{i}) {s.start_at.strftime('%d.%m.%Y %H:%M')}")
    lines.append("Подтвердите номер (1–" + str(len(slots)) + ") или напишите «подтверждаю» для первого.")
    return "\n".join(lines), slots


async def _create_appointment_from_confirmed_slot(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    client_id: uuid.UUID,
    idempotency_key: str,
    slot_index: int,
    booking_context: dict,
) -> bool:
    """Create one appointment from booking_context slots[slot_index]. Returns True if created."""
    slots = booking_context.get("slots") or []
    if slot_index < 0 or slot_index >= len(slots):
        return False
    s = slots[slot_index]
    start_at = datetime.fromisoformat(s["start_at"].replace("Z", "+00:00")) if isinstance(s["start_at"], str) else s["start_at"]
    if start_at.tzinfo:
        start_at = start_at.replace(tzinfo=None)
    service_id = uuid.UUID(booking_context["service_id"])
    doctor_id = uuid.UUID(s.get("doctor_id") or booking_context["doctor_id"])
    branch_id = uuid.UUID(s.get("branch_id") or booking_context["branch_id"])
    try:
        data = AppointmentCreate(
            client_id=client_id,
            doctor_id=doctor_id,
            branch_id=branch_id,
            service_id=service_id,
            start_at=start_at,
            idempotency_key=idempotency_key,
            source="web_widget",
        )
        await create_appointment(db, tenant_id, user_id=None, data=data)
        return True
    except (ConflictError, Exception):
        return False


async def widget_init(db: AsyncSession, tenant_slug: str) -> dict:
    tenant = await get_tenant_by_slug(db, tenant_slug)
    if not tenant:
        return None
    clinic_name = tenant.name
    welcome_message = DEFAULT_WELCOME
    clinics = await _get_first_clinic(db, tenant.id)
    if clinics:
        clinic_name = clinics.name
    if tenant.settings and isinstance(tenant.settings, dict):
        welcome_message = tenant.settings.get("widget_welcome_message") or welcome_message
    client = await _get_or_create_anonymous_client(db, tenant.id)
    await emit_event(db, tenant.id, "lead_created", "client", client.id, {"channel": WIDGET_CHANNEL})
    session_token = create_widget_session_token(
        client_id=str(client.id),
        tenant_id=str(tenant.id),
    )
    return {
        "session_token": session_token,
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
    conv = await get_conversation_by_client_channel(db, tenant_id, client_id, WIDGET_CHANNEL)
    if not conv:
        return {"status": "ai", "typing": False}
    if conv.status == ConversationStatus.ESCALATED or conv.assigned_user_id:
        status = "human"
    else:
        status = "ai"
    return {"status": status, "typing": False}


async def widget_send_message(
    db: AsyncSession,
    session_token: str,
    text: str,
) -> dict | None:
    parsed = _parse_session_token(session_token)
    if not parsed:
        return None
    client_id, tenant_id = parsed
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
        bc = conv.booking_context or {}
        if bc.get("state") == "slots_offered" and bc.get("slots"):
            slot_index = _parse_slot_confirmation(text, len(bc["slots"]))
            if slot_index is not None:
                idempotency_key = f"widget:{conv.id}:{client_msg.id}"
                created = await _create_appointment_from_confirmed_slot(
                    db, tenant_id, client_id, idempotency_key, slot_index, bc
                )
                conv.booking_context = None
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
                ai_response = "Запись создана. Ожидайте подтверждения по телефону или в чате." if created else "К сожалению, этот слот уже занят. Выберите другой номер из списка выше."
            else:
                ai_response = "Напишите номер слота (1–" + str(len(bc["slots"])) + ") или «подтверждаю» для первого."
        elif classification.intent == "book_appointment" and classification.confidence >= 0.7:
            reply_text, _ = await _offer_slots_and_save_context(db, conv, tenant_id, client_id)
            ai_response = reply_text
        elif classification.suggested_response and classification.confidence >= 0.7:
            ai_response = classification.suggested_response
        else:
            ai_response = None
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
