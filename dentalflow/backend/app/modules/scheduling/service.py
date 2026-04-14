import hashlib
import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scheduling import Appointment
from app.models.tenant import WorkingHours, Holiday, Service, DoctorBranch, Branch, Doctor, ServiceDoctorBranch
from app.models.client import Client
from app.models.notification import Reminder
from app.models.enums import ReminderType, ReminderStatus
from app.models.enums import AppointmentStatus
from app.schemas.scheduling import AppointmentCreate, AppointmentReschedule, SlotResponse
from app.core.exceptions import ConflictError, NotFoundError, ForbiddenError
from app.core.deps import check_tenant_id
from app.modules.analytics.service import emit_event
from app.workers.confirmation import (
    send_booking_confirmation,
    send_cancellation_confirmation,
    send_reschedule_confirmation,
)
from app.modules.tenant.service import (
    get_required_previous_services_for_service,
    get_required_previous_services_for_scenario,
    client_has_service_completed_or_scheduled,
)


def _as_naive_utc(dt: datetime | None) -> datetime | None:
    """Appointment.start_at is stored without tzinfo; asyncpg rejects mixing aware/naive in WHERE."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def _appointment_lock_key(doctor_id: uuid.UUID, start_at: datetime) -> int:
    """Stable bigint for pg_advisory_xact_lock (same doctor+slot => same key)."""
    raw = f"{doctor_id}{start_at.isoformat()}".encode()
    h = hashlib.sha256(raw).digest()
    return int.from_bytes(h[:8], "big") % (2**63)


def _merge_intervals(intervals: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    """Merge overlapping intervals. intervals are (start, end) sorted by start."""
    if not intervals:
        return []
    out = [intervals[0]]
    for s, e in intervals[1:]:
        if s <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((s, e))
    return out


def _subtract_blocks(
    windows: list[tuple[datetime, datetime]],
    blocks: list[tuple[datetime, datetime]],
) -> list[tuple[datetime, datetime]]:
    """Subtract blocks from windows. blocks are (start, end) to exclude."""
    for b_start, b_end in sorted(blocks):
        new_windows = []
        for w_start, w_end in windows:
            if b_end <= w_start or b_start >= w_end:
                new_windows.append((w_start, w_end))
            else:
                if w_start < b_start:
                    new_windows.append((w_start, min(w_end, b_start)))
                if b_end < w_end:
                    new_windows.append((max(w_start, b_end), w_end))
        windows = new_windows
    return windows


def _branch_tz(branch: Branch | None) -> timezone | ZoneInfo:
    if not branch or not branch.timezone:
        return timezone.utc
    try:
        return ZoneInfo(branch.timezone)
    except Exception:
        return timezone.utc


async def get_available_slots(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    doctor_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    service_id: uuid.UUID | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> list[SlotResponse]:
    now_utc = datetime.now(timezone.utc)
    branch: Branch | None = None
    if branch_id:
        r = await db.execute(
            select(Branch).where(
                Branch.id == branch_id,
                Branch.tenant_id == tenant_id,
                Branch.is_active == True,
            )
        )
        branch = r.scalar_one_or_none()
    tz = _branch_tz(branch)
    now_local = now_utc.astimezone(tz)
    if from_date:
        start_local = from_date.astimezone(tz) if from_date.tzinfo else from_date.replace(tzinfo=timezone.utc).astimezone(tz)
    else:
        start_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        end_local = to_date.astimezone(tz) if to_date.tzinfo else to_date.replace(tzinfo=timezone.utc).astimezone(tz)
    else:
        end_local = start_local + timedelta(days=14)
    start_dt_utc = start_local.astimezone(timezone.utc).replace(tzinfo=None)
    end_dt_utc = end_local.astimezone(timezone.utc).replace(tzinfo=None)

    duration_minutes = 30
    buffer_minutes = 0
    if service_id:
        r = await db.execute(
            select(Service).where(
                Service.id == service_id,
                Service.tenant_id == tenant_id,
                Service.is_active == True,
            )
        )
        svc = r.scalar_one_or_none()
        if svc:
            duration_minutes = svc.duration_minutes
            buffer_minutes = svc.buffer_minutes or 0

    q_wh = select(WorkingHours).where(WorkingHours.tenant_id == tenant_id)
    if doctor_id is not None:
        q_wh = q_wh.where(
            (WorkingHours.doctor_id == doctor_id) | (WorkingHours.doctor_id.is_(None))
        )
    if branch_id is not None:
        q_wh = q_wh.where(
            (WorkingHours.branch_id == branch_id) | (WorkingHours.branch_id.is_(None))
        )
    r = await db.execute(q_wh)
    working_hours = list(r.scalars().all())

    r = await db.execute(
        select(Holiday).where(
            Holiday.tenant_id == tenant_id,
            Holiday.date >= start_local.date(),
            Holiday.date <= end_local.date(),
        )
    )
    holidays = {h.date for h in r.scalars().all() if h.branch_id is None or h.branch_id == branch_id}

    if doctor_id is None:
        return []
    if service_id and branch_id:
        r = await db.execute(
            select(ServiceDoctorBranch).where(
                ServiceDoctorBranch.service_id == service_id,
                ServiceDoctorBranch.doctor_id == doctor_id,
                ServiceDoctorBranch.branch_id == branch_id,
            )
        )
        if not r.scalar_one_or_none():
            return []

    r = await db.execute(
        select(Appointment).where(
            Appointment.tenant_id == tenant_id,
            Appointment.doctor_id == doctor_id,
            Appointment.start_at < end_dt_utc,
            Appointment.end_at > start_dt_utc,
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.deleted_at.is_(None),
        )
    )
    appointments = list(r.scalars().all())

    windows: list[tuple[datetime, datetime]] = []
    current_date = start_local.date()
    end_date = end_local.date()
    while current_date <= end_date:
        if current_date in holidays:
            current_date += timedelta(days=1)
            continue
        dow = current_date.weekday()
        for wh in working_hours:
            if wh.day_of_week != dow:
                continue
            if doctor_id and wh.doctor_id and wh.doctor_id != doctor_id:
                continue
            if branch_id and wh.branch_id and wh.branch_id != branch_id:
                continue
            w_start_local = datetime.combine(current_date, wh.start_time, tzinfo=tz)
            w_end_local = datetime.combine(current_date, wh.end_time, tzinfo=tz)
            w_start = w_start_local.astimezone(timezone.utc).replace(tzinfo=None)
            w_end = w_end_local.astimezone(timezone.utc).replace(tzinfo=None)
            if w_end > start_dt_utc and w_start < end_dt_utc:
                windows.append((max(w_start, start_dt_utc), min(w_end, end_dt_utc)))
        current_date += timedelta(days=1)

    windows = _merge_intervals(sorted(windows))

    blocks = []
    for a in appointments:
        blocks.append((a.start_at - timedelta(minutes=buffer_minutes), a.end_at + timedelta(minutes=buffer_minutes)))
    windows = _subtract_blocks(windows, blocks)

    slots: list[SlotResponse] = []
    slot_delta = timedelta(minutes=duration_minutes)
    now_naive = now_utc.replace(tzinfo=None)
    for w_start, w_end in windows:
        slot_start = w_start
        while slot_start + slot_delta <= w_end and slot_start >= now_naive:
            if doctor_id and branch_id:
                slots.append(
                    SlotResponse(
                        start_at=slot_start,
                        end_at=slot_start + slot_delta,
                        doctor_id=doctor_id,
                        branch_id=branch_id,
                    )
                )
            slot_start += slot_delta
            if len(slots) >= 100:
                return slots
    return slots


async def create_appointment(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID | None,
    data: AppointmentCreate,
) -> Appointment:
    if data.idempotency_key:
        r = await db.execute(
            select(Appointment).where(
                Appointment.tenant_id == tenant_id,
                Appointment.idempotency_key == data.idempotency_key,
            )
        )
        existing = r.scalar_one_or_none()
        if existing:
            return existing

    r = await db.execute(
        select(Client).where(
            Client.id == data.client_id,
            Client.tenant_id == tenant_id,
        )
    )
    if not r.scalar_one_or_none():
        raise NotFoundError("Client not found or does not belong to this tenant")

    r = await db.execute(
        select(Doctor).where(
            Doctor.id == data.doctor_id,
            Doctor.tenant_id == tenant_id,
        )
    )
    if not r.scalar_one_or_none():
        raise NotFoundError("Doctor not found or does not belong to this tenant")

    r = await db.execute(
        select(Branch).where(
            Branch.id == data.branch_id,
            Branch.tenant_id == tenant_id,
        )
    )
    branch = r.scalar_one_or_none()
    if not branch:
        raise NotFoundError("Branch not found or does not belong to this tenant")

    r = await db.execute(
        select(Service).where(
            Service.id == data.service_id,
            Service.tenant_id == tenant_id,
        )
    )
    service = r.scalar_one_or_none()
    if not service:
        raise NotFoundError("Service not found or does not belong to this tenant")

    r = await db.execute(
        select(DoctorBranch).where(
            DoctorBranch.doctor_id == data.doctor_id,
            DoctorBranch.branch_id == data.branch_id,
        )
    )
    if not r.scalar_one_or_none():
        raise ForbiddenError("Doctor is not assigned to this branch")

    r = await db.execute(
        select(ServiceDoctorBranch).where(
            ServiceDoctorBranch.service_id == data.service_id,
            ServiceDoctorBranch.doctor_id == data.doctor_id,
            ServiceDoctorBranch.branch_id == data.branch_id,
        )
    )
    if not r.scalar_one_or_none():
        raise ForbiddenError("Service is not available for this doctor at this branch")

    # When booking within a scenario (e.g. widget), check previous steps. Otherwise allow (e.g. manual create from dashboard).
    if data.scenario_id:
        required_previous = await get_required_previous_services_for_scenario(
            db, tenant_id, data.scenario_id, data.service_id
        )
    else:
        # Manual booking from dashboard or standalone service: no prerequisite check
        required_previous = []
    missing: list[uuid.UUID] = []
    for prev_service_id, _ in required_previous:
        has = await client_has_service_completed_or_scheduled(
            db, tenant_id, data.client_id, prev_service_id
        )
        if not has:
            missing.append(prev_service_id)
    if missing:
        r = await db.execute(
            select(Service).where(
                Service.id.in_(missing),
                Service.tenant_id == tenant_id,
            )
        )
        names = [s.name for s in r.scalars().all()]
        raise ForbiddenError(
            "Сначала необходимо пройти: " + ", ".join(names),
            detail={"error_code": "prerequisite_not_met", "required_services": [str(sid) for sid in missing]},
        )

    duration_minutes = service.duration_minutes
    buffer_minutes = service.buffer_minutes or 0
    end_at = data.start_at + timedelta(minutes=duration_minutes)

    # Advisory lock so concurrent creates for same doctor+time serialize
    lock_key = _appointment_lock_key(data.doctor_id, data.start_at)
    await db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key})

    # Conflict check
    r = await db.execute(
        select(Appointment).where(
            Appointment.tenant_id == tenant_id,
            Appointment.doctor_id == data.doctor_id,
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.deleted_at.is_(None),
            Appointment.start_at < end_at + timedelta(minutes=buffer_minutes),
            Appointment.end_at > data.start_at - timedelta(minutes=buffer_minutes),
        )
    )
    for existing in r.scalars().all():
        if existing.start_at < end_at + timedelta(minutes=buffer_minutes) and existing.end_at > data.start_at - timedelta(minutes=buffer_minutes):
            raise ConflictError("Time slot conflicts with an existing appointment")

    # Re-check immediately before insert (same transaction, after lock)
    r2 = await db.execute(
        select(Appointment).where(
            Appointment.tenant_id == tenant_id,
            Appointment.doctor_id == data.doctor_id,
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.deleted_at.is_(None),
            Appointment.start_at < end_at + timedelta(minutes=buffer_minutes),
            Appointment.end_at > data.start_at - timedelta(minutes=buffer_minutes),
        )
    )
    if r2.scalar_one_or_none():
        raise ConflictError("Time slot conflicts with an existing appointment")

    appointment = Appointment(
        tenant_id=tenant_id,
        client_id=data.client_id,
        doctor_id=data.doctor_id,
        branch_id=data.branch_id,
        service_id=data.service_id,
        start_at=data.start_at,
        end_at=end_at,
        status=AppointmentStatus.CONFIRMED,
        idempotency_key=data.idempotency_key,
        source=data.source,
        created_by=user_id,  # None for widget/API without user
    )
    db.add(appointment)
    await db.flush()
    reminder_24h = Reminder(
        tenant_id=tenant_id,
        appointment_id=appointment.id,
        type=ReminderType.REMINDER,
        scheduled_at=data.start_at - timedelta(hours=24),
        channel="email",
    )
    reminder_2h = Reminder(
        tenant_id=tenant_id,
        appointment_id=appointment.id,
        type=ReminderType.REMINDER,
        scheduled_at=data.start_at - timedelta(hours=2),
        channel="email",
    )
    db.add(reminder_24h)
    db.add(reminder_2h)
    await db.flush()
    await emit_event(db, tenant_id, "appointment_created", "appointment", appointment.id, None)
    await emit_event(db, tenant_id, "appointment_confirmed", "appointment", appointment.id, None)
    send_booking_confirmation.delay(str(appointment.id), str(tenant_id))
    return appointment


async def list_appointments(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    doctor_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    client_id: uuid.UUID | None = None,
    status: str | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    page: int = 1,
    size: int = 20,
) -> list[Appointment]:
    q = select(Appointment).where(Appointment.tenant_id == tenant_id, Appointment.deleted_at.is_(None))
    if doctor_id is not None:
        q = q.where(Appointment.doctor_id == doctor_id)
    if branch_id is not None:
        q = q.where(Appointment.branch_id == branch_id)
    if client_id is not None:
        q = q.where(Appointment.client_id == client_id)
    if status is not None:
        q = q.where(Appointment.status == AppointmentStatus(status))
    if from_date is not None:
        q = q.where(Appointment.start_at >= _as_naive_utc(from_date))
    if to_date is not None:
        q = q.where(Appointment.start_at <= _as_naive_utc(to_date))
    q = q.order_by(Appointment.start_at.desc()).offset((page - 1) * size).limit(size)
    r = await db.execute(q)
    return list(r.scalars().all())


async def get_appointment(
    db: AsyncSession, appointment_id: uuid.UUID, tenant_id: uuid.UUID
) -> Appointment | None:
    r = await db.execute(
        select(Appointment).where(
            Appointment.id == appointment_id,
            Appointment.tenant_id == tenant_id,
            Appointment.deleted_at.is_(None),
        )
    )
    appt = r.scalar_one_or_none()
    if appt:
        check_tenant_id(appt.tenant_id, str(tenant_id))
    return appt


async def cancel_appointment(
    db: AsyncSession, appointment_id: uuid.UUID, tenant_id: uuid.UUID, reason: str
) -> Appointment | None:
    appt = await get_appointment(db, appointment_id, tenant_id)
    if not appt:
        return None
    appt.cancellation_reason = (reason or "").strip()
    appt.status = AppointmentStatus.CANCELLED
    r = await db.execute(
        select(Reminder).where(
            Reminder.appointment_id == appointment_id,
            Reminder.tenant_id == tenant_id,
            Reminder.status == ReminderStatus.PENDING,
        )
    )
    for reminder in r.scalars().all():
        reminder.status = ReminderStatus.CANCELLED
    await db.flush()
    await emit_event(db, tenant_id, "appointment_cancelled", "appointment", appointment_id, None)
    send_cancellation_confirmation.delay(str(appointment_id), str(tenant_id))
    return appt


async def confirm_appointment(
    db: AsyncSession, appointment_id: uuid.UUID, tenant_id: uuid.UUID
) -> Appointment | None:
    appt = await get_appointment(db, appointment_id, tenant_id)
    if not appt:
        return None
    if appt.status != AppointmentStatus.PENDING_CONFIRMATION:
        raise ForbiddenError(
            "Appointment can only be confirmed from pending_confirmation status",
            detail={"current_status": appt.status.value},
        )
    appt.status = AppointmentStatus.CONFIRMED
    await db.flush()
    await emit_event(db, tenant_id, "appointment_confirmed", "appointment", appointment_id, None)
    return appt


async def complete_appointment(
    db: AsyncSession, appointment_id: uuid.UUID, tenant_id: uuid.UUID
) -> Appointment | None:
    appt = await get_appointment(db, appointment_id, tenant_id)
    if not appt:
        return None
    if appt.status not in (AppointmentStatus.CONFIRMED, AppointmentStatus.PENDING_CONFIRMATION):
        raise ForbiddenError(
            "Appointment can only be completed when confirmed or pending confirmation",
            detail={"current_status": appt.status.value},
        )
    appt.status = AppointmentStatus.COMPLETED
    await db.flush()
    await emit_event(db, tenant_id, "appointment_completed", "appointment", appointment_id, None)
    return appt


async def mark_no_show(
    db: AsyncSession, appointment_id: uuid.UUID, tenant_id: uuid.UUID
) -> Appointment | None:
    appt = await get_appointment(db, appointment_id, tenant_id)
    if not appt:
        return None
    if appt.status not in (AppointmentStatus.CONFIRMED, AppointmentStatus.PENDING_CONFIRMATION):
        raise ForbiddenError(
            "No-show can only be marked when confirmed or pending confirmation",
            detail={"current_status": appt.status.value},
        )
    appt.status = AppointmentStatus.NO_SHOW
    await db.flush()
    await emit_event(db, tenant_id, "no_show_marked", "appointment", appointment_id, None)
    return appt


async def reschedule_appointment(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    appointment_id: uuid.UUID,
    data: AppointmentReschedule,
) -> Appointment:
    appt = await get_appointment(db, appointment_id, tenant_id)
    if not appt:
        raise NotFoundError("Appointment not found")
    if appt.status == AppointmentStatus.CANCELLED:
        raise ForbiddenError("Cannot reschedule a cancelled appointment")
    if appt.status in (AppointmentStatus.COMPLETED, AppointmentStatus.NO_SHOW):
        raise ForbiddenError("Cannot reschedule a completed or no-show appointment")

    r = await db.execute(
        select(Service).where(
            Service.id == appt.service_id,
            Service.tenant_id == tenant_id,
        )
    )
    service = r.scalar_one_or_none()
    if not service:
        raise NotFoundError("Service not found")
    duration_minutes = service.duration_minutes
    buffer_minutes = service.buffer_minutes or 0
    new_start = data.start_at
    if new_start.tzinfo:
        new_start = new_start.replace(tzinfo=None)
    new_end = new_start + timedelta(minutes=duration_minutes)

    lock_key = _appointment_lock_key(appt.doctor_id, new_start)
    await db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key})

    r = await db.execute(
        select(Appointment).where(
            Appointment.tenant_id == tenant_id,
            Appointment.doctor_id == appt.doctor_id,
            Appointment.id != appointment_id,
            Appointment.deleted_at.is_(None),
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.start_at < new_end + timedelta(minutes=buffer_minutes),
            Appointment.end_at > new_start - timedelta(minutes=buffer_minutes),
        )
    )
    for existing in r.scalars().all():
        if existing.start_at < new_end + timedelta(minutes=buffer_minutes) and existing.end_at > new_start - timedelta(minutes=buffer_minutes):
            raise ConflictError("Time slot conflicts with an existing appointment")

    appt.start_at = new_start
    appt.end_at = new_end
    appt.status = AppointmentStatus.RESCHEDULED
    r_rem = await db.execute(
        select(Reminder).where(
            Reminder.appointment_id == appointment_id,
            Reminder.tenant_id == tenant_id,
            Reminder.status == ReminderStatus.PENDING,
        )
    )
    for rem in r_rem.scalars().all():
        rem.status = ReminderStatus.CANCELLED
    reminder_24h = Reminder(
        tenant_id=tenant_id,
        appointment_id=appt.id,
        type=ReminderType.REMINDER,
        scheduled_at=new_start - timedelta(hours=24),
        channel="email",
    )
    reminder_2h = Reminder(
        tenant_id=tenant_id,
        appointment_id=appt.id,
        type=ReminderType.REMINDER,
        scheduled_at=new_start - timedelta(hours=2),
        channel="email",
    )
    db.add(reminder_24h)
    db.add(reminder_2h)
    await db.flush()
    await emit_event(db, tenant_id, "appointment_rescheduled", "appointment", appointment_id, None)
    send_reschedule_confirmation.delay(str(appointment_id), str(tenant_id))
    return appt
