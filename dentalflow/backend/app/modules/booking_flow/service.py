import uuid
from datetime import datetime, timedelta
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import log as audit_log
from app.core.exceptions import ConflictError
from app.models.booking_session import BookingSession
from app.models.conversation import Conversation, Message
from app.models.enums import BookingOfferedBy, ConversationStatus, MessageSenderType
from app.modules.analytics.service import emit_event
from app.modules.booking_session.service import (
    create_booking_session,
    get_slot_by_rank,
    mark_session_appointment_created,
)
from app.modules.scheduling.service import create_appointment, get_available_slots
from app.modules.tenant.service import (
    client_has_service_completed_or_scheduled,
    get_first_scenario_containing_service,
    get_required_previous_services_for_service,
    list_service_availability,
    list_services,
)
from app.schemas.scheduling import AppointmentCreate


_RU_MONTHS: dict[str, int] = {
    "январ": 1,
    "феврал": 2,
    "март": 3,
    "апрел": 4,
    "мая": 5,
    "май": 5,
    "июн": 6,
    "июл": 7,
    "авг": 8,
    "август": 8,
    "сен": 9,
    "сентябр": 9,
    "окт": 10,
    "октябр": 10,
    "ноя": 11,
    "ноябр": 11,
    "дек": 12,
    "декабр": 12,
}


def _extract_ru_month_date(text: str, default_year: int) -> datetime | None:
    t = (text or "").strip().lower()
    m = re.search(r"\b(\d{1,2})\s+([а-яa-z]+)(?:\s+(\d{4}))?\b", t)
    if not m:
        return None
    day = int(m.group(1))
    token = m.group(2)
    year = int(m.group(3)) if m.group(3) else default_year
    month = None
    for key, value in _RU_MONTHS.items():
        if token.startswith(key):
            month = value
            break
    if month is None:
        return None
    try:
        return datetime(year, month, day, 0, 0, 0, 0)
    except ValueError:
        return None


def parse_slot_confirmation(text: str, max_index: int) -> int | None:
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
    match = re.match(r"^(\d+)[)\s.\-]", t) or re.match(r"^(\d+)\s", t) or re.match(r"^(\d+)$", t)
    if match:
        idx = int(match.group(1))
        if 1 <= idx <= max_index:
            return idx - 1
    return None


async def get_recent_chat_messages(
    db: AsyncSession,
    conversation_id: uuid.UUID,
    memory_turns: int = 24,
) -> list[dict[str, str]]:
    r = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc())
    )
    all_msgs = list(r.scalars().all())
    last_n = all_msgs[-memory_turns:] if len(all_msgs) > memory_turns else all_msgs
    return [
        {"role": "user" if m.sender_type == MessageSenderType.CLIENT else "assistant", "content": m.text or ""}
        for m in last_n
    ]


async def offer_slots_and_save_context(
    db: AsyncSession,
    conv: Conversation,
    tenant_id: uuid.UUID,
    client_id: uuid.UUID,
    preferred_text: str | None = None,
    source_message_id: uuid.UUID | None = None,
    offered_by: BookingOfferedBy = BookingOfferedBy.AI,
) -> tuple[str | None, list]:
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
        combo_for_missing = next((a for a in availability if a.service_id == first_missing_service_id), None)
        if combo_for_missing:
            service_id = combo_for_missing.service_id
            doctor_id = combo_for_missing.doctor_id
            branch_id = combo_for_missing.branch_id
            services = await list_services(db, tenant_id)
            service_name = next((s.name for s in services if s.id == first_missing_service_id), "консультация")
            prefix_message = f"Сначала нужна {service_name}. "

    def _preferred_window(text: str | None) -> tuple[datetime, datetime]:
        now = datetime.utcnow()
        t = (text or "").strip().lower()
        # Default: next week starting from tomorrow.
        base_from = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        base_to = base_from + timedelta(days=7)
        if not t:
            return base_from, base_to
        if "сегодня" in t:
            return now.replace(second=0, microsecond=0), now + timedelta(days=7)
        if "завтра" in t:
            start = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            return start, start + timedelta(days=7)
        m_date = re.search(r"(\d{1,2})\.(\d{1,2})(?:\.(\d{4}))?", t)
        if m_date:
            day = int(m_date.group(1))
            month = int(m_date.group(2))
            year = int(m_date.group(3)) if m_date.group(3) else now.year
            try:
                start = datetime(year, month, day, 0, 0, 0, 0)
                return start, start + timedelta(days=7)
            except ValueError:
                return base_from, base_to
        dt_ru = _extract_ru_month_date(t, now.year)
        if dt_ru is not None:
            return dt_ru, dt_ru + timedelta(days=7)
        return base_from, base_to

    from_dt, to_dt = _preferred_window(preferred_text)
    slots = await get_available_slots(
        db,
        tenant_id=tenant_id,
        doctor_id=doctor_id,
        branch_id=branch_id,
        service_id=service_id,
        from_date=from_dt,
        to_date=to_dt,
    )
    def _preferred_target(text: str | None) -> datetime | None:
        t = (text or "").strip().lower()
        if not t:
            return None
        m_time = re.search(r"(\d{1,2}):(\d{2})", t)
        if not m_time:
            return None
        hour = int(m_time.group(1))
        minute = int(m_time.group(2))
        now = datetime.utcnow()
        base_date = now.date()
        if "завтра" in t:
            base_date = (now + timedelta(days=1)).date()
        m_date = re.search(r"(\d{1,2})\.(\d{1,2})(?:\.(\d{4}))?", t)
        if m_date:
            day = int(m_date.group(1))
            month = int(m_date.group(2))
            year = int(m_date.group(3)) if m_date.group(3) else now.year
            try:
                base_date = datetime(year, month, day).date()
            except ValueError:
                pass
        else:
            dt_ru = _extract_ru_month_date(t, now.year)
            if dt_ru is not None:
                base_date = dt_ru.date()
        return datetime(
            base_date.year, base_date.month, base_date.day, hour, minute, 0, 0
        )

    preferred_target = _preferred_target(preferred_text)
    if preferred_target is not None and slots:
        slots = sorted(
            slots,
            key=lambda s: (
                abs((s.start_at.replace(tzinfo=None) - preferred_target).total_seconds()),
                s.start_at,
            ),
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
        offered_by=offered_by,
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
        new_value={
            "slots_count": len(slots),
            "service_id": str(service_id),
            "doctor_id": str(doctor_id),
            "branch_id": str(branch_id),
        },
        ip_address=None,
    )
    lines = [prefix_message] if prefix_message else []
    lines.append("Могу предложить слоты:")
    for i, s in enumerate(slots, 1):
        lines.append(f"{i}) {s.start_at.strftime('%d.%m.%Y %H:%M')}")
    lines.append(f"Подтвердите номер (1–{len(slots)}) или напишите «подтверждаю» для первого.")
    return "\n".join(lines), slots


async def create_appointment_from_booking_session(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    client_id: uuid.UUID,
    idempotency_key: str,
    session: BookingSession,
    slot_rank: int,
    source: str,
) -> tuple[bool, datetime | None]:
    slot = get_slot_by_rank(session, slot_rank)
    if not slot:
        return False, None
    start_at = slot.start_at.replace(tzinfo=None) if slot.start_at.tzinfo else slot.start_at
    try:
        data = AppointmentCreate(
            client_id=client_id,
            doctor_id=slot.doctor_id,
            branch_id=slot.branch_id,
            service_id=slot.service_id,
            start_at=start_at,
            scenario_id=session.scenario_id,
            idempotency_key=idempotency_key,
            source=source,
        )
        await create_appointment(db, tenant_id, user_id=None, data=data)
        await mark_session_appointment_created(db, session)
        return True, start_at
    except (ConflictError, Exception):
        return False, None


def apply_scheduled_status_if_created(conv: Conversation, created: bool) -> None:
    if created:
        conv.status = ConversationStatus.SCHEDULED
