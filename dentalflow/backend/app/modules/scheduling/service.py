import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scheduling import Appointment
from app.models.tenant import WorkingHours, Holiday, Service, DoctorBranch, Branch, Doctor, ServiceDoctorBranch
from app.models.client import Client
from app.models.notification import Reminder
from app.models.enums import ReminderType
from app.models.enums import AppointmentStatus
from app.schemas.scheduling import AppointmentCreate, SlotResponse
from app.core.exceptions import ConflictError, NotFoundError, ForbiddenError
from app.modules.analytics.service import emit_event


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

    duration_minutes = service.duration_minutes
    buffer_minutes = service.buffer_minutes or 0
    end_at = data.start_at + timedelta(minutes=duration_minutes)

    r = await db.execute(
        select(Appointment).where(
            Appointment.tenant_id == tenant_id,
            Appointment.doctor_id == data.doctor_id,
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.start_at < end_at + timedelta(minutes=buffer_minutes),
            Appointment.end_at > data.start_at - timedelta(minutes=buffer_minutes),
        )
    )
    for existing in r.scalars().all():
        if existing.start_at < end_at + timedelta(minutes=buffer_minutes) and existing.end_at > data.start_at - timedelta(minutes=buffer_minutes):
            raise ConflictError("Time slot conflicts with an existing appointment")

    appointment = Appointment(
        tenant_id=tenant_id,
        client_id=data.client_id,
        doctor_id=data.doctor_id,
        branch_id=data.branch_id,
        service_id=data.service_id,
        start_at=data.start_at,
        end_at=end_at,
        status=AppointmentStatus.PENDING_CONFIRMATION,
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
    q = select(Appointment).where(Appointment.tenant_id == tenant_id)
    if doctor_id is not None:
        q = q.where(Appointment.doctor_id == doctor_id)
    if branch_id is not None:
        q = q.where(Appointment.branch_id == branch_id)
    if client_id is not None:
        q = q.where(Appointment.client_id == client_id)
    if status is not None:
        q = q.where(Appointment.status == AppointmentStatus(status))
    if from_date is not None:
        q = q.where(Appointment.start_at >= from_date)
    if to_date is not None:
        q = q.where(Appointment.start_at <= to_date)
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
        )
    )
    return r.scalar_one_or_none()


async def cancel_appointment(
    db: AsyncSession, appointment_id: uuid.UUID, tenant_id: uuid.UUID
) -> Appointment | None:
    appt = await get_appointment(db, appointment_id, tenant_id)
    if not appt:
        return None
    appt.status = AppointmentStatus.CANCELLED
    await db.flush()
    await emit_event(db, tenant_id, "appointment_cancelled", "appointment", appointment_id, None)
    return appt
