"""AI-driven appointment cancel/reschedule with policy gates and booking_context state."""
from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.models.conversation import Conversation
from app.models.enums import AppointmentStatus
from app.models.scheduling import Appointment
from app.core.ai_mutation_policy import (
    AI_MUTATIONS_OFF,
    AI_MUTATIONS_PROPOSE,
    AI_MUTATIONS_SESSION,
    normalize_ai_mutations_policy,
)
from app.core.exceptions import ConflictError
from app.modules.analytics.service import emit_event
from app.modules.scheduling.service import (
    cancel_appointment,
    get_available_slots,
    reschedule_appointment,
)
from app.schemas.scheduling import AppointmentReschedule

logger = logging.getLogger(__name__)

MUTATION_PENDING_TTL_MINUTES = 30
BC_KEY = "ai_mutations"


def _utcnow() -> datetime:
    return datetime.utcnow()


def _get_mut_block(conv: Conversation) -> dict[str, Any]:
    bc = conv.booking_context if isinstance(conv.booking_context, dict) else {}
    block = bc.get(BC_KEY)
    return dict(block) if isinstance(block, dict) else {}


def _set_mut_block(conv: Conversation, block: dict[str, Any] | None) -> None:
    bc = dict(conv.booking_context) if isinstance(conv.booking_context, dict) else {}
    if block:
        bc[BC_KEY] = block
    else:
        bc.pop(BC_KEY, None)
    conv.booking_context = bc if bc else None
    flag_modified(conv, "booking_context")


def _pending_expired(pending: dict[str, Any]) -> bool:
    exp = pending.get("expires_at")
    if not exp:
        return True
    try:
        if isinstance(exp, str):
            dt = datetime.fromisoformat(exp.replace("Z", "+00:00"))
            if dt.tzinfo:
                dt = dt.replace(tzinfo=None)
        else:
            return True
        return _utcnow() > dt
    except Exception:
        return True


def parse_opt_in(text: str) -> bool:
    t = (text or "").strip().lower()
    if not t:
        return False
    if t in ("/allow_edit", "/разрешить"):
        return True
    if "разрешаю" in t and any(
        x in t for x in ("редакт", "измен", "отмен", "перенос", "запись")
    ):
        return True
    if "allow edit" in t or t == "allow":
        return True
    return False


def parse_yes_no(text: str) -> bool | None:
    t = (text or "").strip().lower()
    if not t:
        return None
    if t in ("да", "подтверждаю", "подтверждаем", "ок", "окей", "yes", "y", "ага", "верно"):
        return True
    if t in ("нет", "не", "no", "отмена", "отменить обсуждение"):
        return False
    if re.match(r"^не\s+", t):
        return False
    return None


def _parse_appointment_choice(text: str, n: int) -> int | None:
    return _parse_slot_index(text, n)


def _parse_slot_index(text: str, max_index: int) -> int | None:
    from app.modules.booking_flow.service import parse_slot_confirmation

    return parse_slot_confirmation(text, max_index)


async def _list_upcoming_appointments(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    client_id: uuid.UUID,
) -> list[Appointment]:
    now = _utcnow()
    r = await db.execute(
        select(Appointment)
        .where(
            Appointment.tenant_id == tenant_id,
            Appointment.client_id == client_id,
            Appointment.deleted_at.is_(None),
            Appointment.start_at >= now,
            Appointment.status.in_(
                (
                    AppointmentStatus.PENDING_CONFIRMATION,
                    AppointmentStatus.CONFIRMED,
                    AppointmentStatus.RESCHEDULED,
                )
            ),
        )
        .order_by(Appointment.start_at.asc())
    )
    return list(r.scalars().all())


def _fmt_appt_line(a: Appointment, idx: int) -> str:
    return f"{idx}) {a.start_at.strftime('%d.%m.%Y %H:%M')}"


def _session_trusted_active(block: dict[str, Any]) -> bool:
    if not block.get("session_trusted"):
        return False
    until = block.get("session_trusted_until")
    if not until:
        return False
    try:
        dt = datetime.fromisoformat(str(until).replace("Z", "+00:00"))
        if dt.tzinfo:
            dt = dt.replace(tzinfo=None)
        return _utcnow() <= dt
    except Exception:
        return False


def _grant_session_trust(block: dict[str, Any]) -> None:
    block["session_trusted"] = True
    block["session_trusted_until"] = (_utcnow() + timedelta(hours=24)).isoformat()


async def handle_ai_mutation_flow(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    conv: Conversation,
    client_id: uuid.UUID,
    message_text: str,
    policy: str,
    intent: str,
    confidence: float,
    source_channel: str,
    source_message_id: uuid.UUID | None,
) -> tuple[str | None, bool]:
    """
    Returns (reply, handled). If handled, caller should return reply without normal AI booking path.
    """
    policy = normalize_ai_mutations_policy(policy)
    block = _get_mut_block(conv)
    pending = block.get("pending")
    if isinstance(pending, dict) and pending and _pending_expired(pending):
        block.pop("pending", None)
        _set_mut_block(conv, block)
        pending = None

    text = message_text or ""

    # Global opt-in for session_trusted policy
    if parse_opt_in(text):
        if policy == AI_MUTATIONS_SESSION:
            _grant_session_trust(block)
            _set_mut_block(conv, block)
            await emit_event(
                db,
                tenant_id,
                "ai_mutation_session_trusted",
                "conversation",
                conv.id,
                {"channel": source_channel},
            )
            return (
                "Готово: в этом чате можно переносить и отменять записи. "
                "Напишите, что нужно сделать, или выберите предложенные варианты.",
                True,
            )
        if policy in (AI_MUTATIONS_PROPOSE, AI_MUTATIONS_OFF):
            return (
                "Для этой политики отдельное разрешение не требуется — опишите перенос или отмену, я предложу шаги.",
                True,
            )

    if policy == AI_MUTATIONS_OFF:
        if intent in ("reschedule_request", "cancellation_request") and confidence >= 0.7:
            return (
                "Изменение или отмена записи через чат сейчас отключены в настройках клиники. "
                "Пожалуйста, позвоните в регистратуру — администратор поможет.",
                True,
            )
        return None, False

    if policy == AI_MUTATIONS_SESSION and not _session_trusted_active(block):
        if intent in ("reschedule_request", "cancellation_request") and confidence >= 0.7:
            return (
                "Чтобы я мог(ла) перенести или отменить запись, сначала отправьте: "
                "«разрешаю редактировать запись» или команду /allow_edit.",
                True,
            )
        return None, False

    # --- Pending state machine ---
    if isinstance(pending, dict) and pending.get("kind"):
        kind = pending.get("kind")
        step = pending.get("step")

        if kind == "cancel":
            appt_id_raw = pending.get("appointment_id")
            if step == "confirm_cancel" and appt_id_raw:
                yn = parse_yes_no(text)
                if yn is False:
                    block.pop("pending", None)
                    _set_mut_block(conv, block)
                    return "Хорошо, отмену не делаю.", True
                if yn is True:
                    try:
                        aid = uuid.UUID(str(appt_id_raw))
                    except Exception:
                        block.pop("pending", None)
                        _set_mut_block(conv, block)
                        return "Не удалось подтвердить отмену. Начните запрос снова.", True
                    idem = f"ai_cancel:{source_channel}:{conv.id}:{aid}:{source_message_id or 'na'}"
                    ap = await cancel_appointment(db, aid, tenant_id, "Отмена через чат (ИИ)")
                    if not ap:
                        block.pop("pending", None)
                        _set_mut_block(conv, block)
                        return "Запись не найдена или уже недоступна для отмены.", True
                    block.pop("pending", None)
                    _set_mut_block(conv, block)
                    await emit_event(
                        db,
                        tenant_id,
                        "ai_appointment_mutation_confirmed",
                        "appointment",
                        aid,
                        {"action": "cancel", "channel": source_channel},
                    )
                    return (
                        f"Запись на {ap.start_at.strftime('%d.%m.%Y %H:%M')} отменена. "
                        "Если нужно записаться снова — напишите.",
                        True,
                    )
                return "Ответьте «да» для отмены или «нет», чтобы оставить запись.", True

            if step == "pick_appointment":
                ids = pending.get("appointment_ids") or []
                choice = _parse_appointment_choice(text, len(ids))
                if choice is None:
                    return "Выберите номер записи из списка (1–" + str(len(ids)) + ").", True
                try:
                    aid = uuid.UUID(str(ids[choice]))
                except Exception:
                    return "Некорректный выбор. Повторите номер.", True
                r = await db.execute(
                    select(Appointment).where(
                        Appointment.id == aid,
                        Appointment.tenant_id == tenant_id,
                        Appointment.client_id == client_id,
                    )
                )
                ap = r.scalar_one_or_none()
                if not ap:
                    block.pop("pending", None)
                    _set_mut_block(conv, block)
                    return "Запись не найдена.", True
                exp = _utcnow() + timedelta(minutes=MUTATION_PENDING_TTL_MINUTES)
                block["pending"] = {
                    "kind": "cancel",
                    "step": "confirm_cancel",
                    "appointment_id": str(aid),
                    "expires_at": exp.isoformat(),
                }
                _set_mut_block(conv, block)
                await emit_event(
                    db,
                    tenant_id,
                    "ai_appointment_mutation_proposed",
                    "appointment",
                    aid,
                    {"action": "cancel_confirm", "channel": source_channel},
                )
                return (
                    f"Отменить запись на {ap.start_at.strftime('%d.%m.%Y %H:%M')}? "
                    "Ответьте «да» или «нет».",
                    True,
                )

        if kind == "reschedule":
            appt_id_raw = pending.get("appointment_id")
            if step == "pick_appointment":
                ids = pending.get("appointment_ids") or []
                choice = _parse_appointment_choice(text, len(ids))
                if choice is None:
                    return "Выберите номер записи из списка (1–" + str(len(ids)) + ").", True
                try:
                    aid = uuid.UUID(str(ids[choice]))
                except Exception:
                    return "Некорректный выбор.", True
                r = await db.execute(
                    select(Appointment).where(
                        Appointment.id == aid,
                        Appointment.tenant_id == tenant_id,
                        Appointment.client_id == client_id,
                    )
                )
                ap = r.scalar_one_or_none()
                if not ap:
                    block.pop("pending", None)
                    _set_mut_block(conv, block)
                    return "Запись не найдена.", True
                from_dt = _utcnow().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
                to_dt = from_dt + timedelta(days=14)
                slots = await get_available_slots(
                    db,
                    tenant_id=tenant_id,
                    doctor_id=ap.doctor_id,
                    branch_id=ap.branch_id,
                    service_id=ap.service_id,
                    from_date=from_dt,
                    to_date=to_dt,
                )
                slots = slots[:5]
                if not slots:
                    block.pop("pending", None)
                    _set_mut_block(conv, block)
                    return (
                        "Нет свободных слотов для переноса в ближайшие две недели. "
                        "Позвоните в клинику для подбора времени.",
                        True,
                    )
                slot_iso = [s.start_at.isoformat() if hasattr(s.start_at, "isoformat") else str(s.start_at) for s in slots]
                exp = _utcnow() + timedelta(minutes=MUTATION_PENDING_TTL_MINUTES)
                block["pending"] = {
                    "kind": "reschedule",
                    "step": "pick_slot",
                    "appointment_id": str(aid),
                    "slot_starts": slot_iso,
                    "expires_at": exp.isoformat(),
                }
                _set_mut_block(conv, block)
                await emit_event(
                    db,
                    tenant_id,
                    "ai_appointment_mutation_proposed",
                    "appointment",
                    aid,
                    {"action": "reschedule_slots", "channel": source_channel},
                )
                lines = ["Выберите новый слот по номеру:"]
                for i, s in enumerate(slots, 1):
                    lines.append(f"{i}) {s.start_at.strftime('%d.%m.%Y %H:%M')}")
                lines.append("Или напишите «подтверждаю» для первого варианта.")
                return "\n".join(lines), True

            if step == "pick_slot" and appt_id_raw:
                slot_starts = pending.get("slot_starts") or []
                idx = _parse_slot_index(text, len(slot_starts))
                if idx is None:
                    return "Выберите номер слота из списка.", True
                try:
                    aid = uuid.UUID(str(appt_id_raw))
                    new_start = datetime.fromisoformat(str(slot_starts[idx]).replace("Z", "+00:00"))
                    if new_start.tzinfo:
                        new_start = new_start.replace(tzinfo=None)
                except Exception:
                    return "Не удалось обработать выбор. Попробуйте ещё раз.", True
                exp = _utcnow() + timedelta(minutes=MUTATION_PENDING_TTL_MINUTES)
                block["pending"] = {
                    "kind": "reschedule",
                    "step": "confirm_reschedule",
                    "appointment_id": str(aid),
                    "new_start_at": new_start.isoformat(),
                    "expires_at": exp.isoformat(),
                }
                _set_mut_block(conv, block)
                return (
                    f"Перенести запись на {new_start.strftime('%d.%m.%Y %H:%M')}? Ответьте «да» или «нет».",
                    True,
                )

            if step == "confirm_reschedule" and appt_id_raw:
                yn = parse_yes_no(text)
                if yn is False:
                    block.pop("pending", None)
                    _set_mut_block(conv, block)
                    return "Хорошо, перенос не выполняю.", True
                if yn is True:
                    try:
                        aid = uuid.UUID(str(appt_id_raw))
                        ns = pending.get("new_start_at")
                        new_start = datetime.fromisoformat(str(ns).replace("Z", "+00:00"))
                        if new_start.tzinfo:
                            new_start = new_start.replace(tzinfo=None)
                    except Exception:
                        block.pop("pending", None)
                        _set_mut_block(conv, block)
                        return "Не удалось подтвердить перенос.", True
                    try:
                        await reschedule_appointment(
                            db,
                            tenant_id,
                            aid,
                            AppointmentReschedule(start_at=new_start),
                        )
                    except ConflictError:
                        block.pop("pending", None)
                        _set_mut_block(conv, block)
                        return (
                            "Не удалось перенести запись (слот мог занять другого пациента). "
                            "Попробуйте другой слот или позвоните в клинику."
                        ), True
                    except Exception:
                        logger.exception("reschedule from AI flow")
                        block.pop("pending", None)
                        _set_mut_block(conv, block)
                        return (
                            "Не удалось перенести запись. Попробуйте позже или позвоните в клинику."
                        ), True
                    block.pop("pending", None)
                    _set_mut_block(conv, block)
                    await emit_event(
                        db,
                        tenant_id,
                        "ai_appointment_mutation_confirmed",
                        "appointment",
                        aid,
                        {"action": "reschedule", "channel": source_channel},
                    )
                    return (
                        f"Готово, запись перенесена на {new_start.strftime('%d.%m.%Y %H:%M')}.",
                        True,
                    )
                return "Ответьте «да» для переноса или «нет», чтобы отменить действие.", True

    # --- New intent ---
    if intent not in ("reschedule_request", "cancellation_request") or confidence < 0.7:
        return None, False

    appts = await _list_upcoming_appointments(db, tenant_id, client_id)
    if not appts:
        return (
            "У вас нет предстоящих записей, которые можно изменить через чат. "
            "Если нужна новая запись — напишите желаемую дату.",
            True,
        )

    if intent == "cancellation_request":
        exp = _utcnow() + timedelta(minutes=MUTATION_PENDING_TTL_MINUTES)
        if len(appts) == 1:
            a = appts[0]
            block["pending"] = {
                "kind": "cancel",
                "step": "confirm_cancel",
                "appointment_id": str(a.id),
                "expires_at": exp.isoformat(),
            }
            _set_mut_block(conv, block)
            await emit_event(
                db,
                tenant_id,
                "ai_appointment_mutation_proposed",
                "appointment",
                a.id,
                {"action": "cancel_confirm", "channel": source_channel},
            )
            return (
                f"Отменить запись на {a.start_at.strftime('%d.%m.%Y %H:%M')}? "
                "Ответьте «да» или «нет».",
                True,
            )
        ids = [str(x.id) for x in appts]
        block["pending"] = {
            "kind": "cancel",
            "step": "pick_appointment",
            "appointment_ids": ids,
            "expires_at": exp.isoformat(),
        }
        _set_mut_block(conv, block)
        lines = ["У вас несколько записей. Какую отменить? Введите номер:"]
        for i, a in enumerate(appts, 1):
            lines.append(_fmt_appt_line(a, i))
        return "\n".join(lines), True

    # reschedule_request
    exp = _utcnow() + timedelta(minutes=MUTATION_PENDING_TTL_MINUTES)
    if len(appts) == 1:
        a = appts[0]
        from_dt = _utcnow().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        to_dt = from_dt + timedelta(days=14)
        slots = await get_available_slots(
            db,
            tenant_id=tenant_id,
            doctor_id=a.doctor_id,
            branch_id=a.branch_id,
            service_id=a.service_id,
            from_date=from_dt,
            to_date=to_dt,
        )
        slots = slots[:5]
        if not slots:
            return (
                "Нет свободных слотов для переноса в ближайшие две недели. "
                "Позвоните в клинику для подбора времени.",
                True,
            )
        slot_iso = [
            s.start_at.isoformat() if hasattr(s.start_at, "isoformat") else str(s.start_at) for s in slots
        ]
        block["pending"] = {
            "kind": "reschedule",
            "step": "pick_slot",
            "appointment_id": str(a.id),
            "slot_starts": slot_iso,
            "expires_at": exp.isoformat(),
        }
        _set_mut_block(conv, block)
        await emit_event(
            db,
            tenant_id,
            "ai_appointment_mutation_proposed",
            "appointment",
            a.id,
            {"action": "reschedule_slots", "channel": source_channel},
        )
        lines = ["Выберите новый слот по номеру:"]
        for i, s in enumerate(slots, 1):
            lines.append(f"{i}) {s.start_at.strftime('%d.%m.%Y %H:%M')}")
        lines.append("Или напишите «подтверждаю» для первого варианта.")
        return "\n".join(lines), True

    ids = [str(x.id) for x in appts]
    block["pending"] = {
        "kind": "reschedule",
        "step": "pick_appointment",
        "appointment_ids": ids,
        "expires_at": exp.isoformat(),
    }
    _set_mut_block(conv, block)
    lines = ["У вас несколько записей. Какую перенести? Введите номер:"]
    for i, a in enumerate(appts, 1):
        lines.append(_fmt_appt_line(a, i))
    return "\n".join(lines), True
