import uuid
import unicodedata
from datetime import date, time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import flag_modified

from app.models.tenant import (
    Tenant,
    Clinic,
    Branch,
    Doctor,
    Service,
    WorkingHours,
    Holiday,
    DoctorBranch,
    ServiceDoctorBranch,
    BookingScenario,
    ScenarioStep,
    ScheduleTemplate,
)
from app.models.scheduling import Appointment
from app.models.enums import AppointmentStatus
from app.core.exceptions import ConflictError, ForbiddenError
from app.core.ai_mutation_policy import normalize_ai_mutations_policy

from app.schemas.tenant import (
    ClinicCreate,
    BranchCreate,
    DoctorCreate,
    ServiceCreate,
    ServiceAvailabilityCreate,
    WorkingHoursCreate,
    HolidayCreate,
    ScenarioCreate,
    ScenarioUpdate,
    ScenarioStepCreate,
    ScheduleTemplateCreate,
)
from fastapi import status
from app.core.exceptions import AppException, NotFoundError, ForbiddenError, ConflictError
from app.core.normalize import validate_timezone


async def get_tenant(db: AsyncSession, tenant_id: uuid.UUID) -> Tenant | None:
    r = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    return r.scalar_one_or_none()


async def get_tenant_by_slug(db: AsyncSession, slug: str) -> Tenant | None:
    """Match tenant slug with Unicode NFC/NFD variants (URLs and DB may differ in normalization)."""
    if not slug or not str(slug).strip():
        return None
    raw = str(slug).strip()
    nfc = unicodedata.normalize("NFC", raw)
    nfd = unicodedata.normalize("NFD", raw)
    variants = list(dict.fromkeys([raw, nfc, nfd]))
    r = await db.execute(select(Tenant).where(Tenant.slug.in_(variants), Tenant.is_active == True).limit(1))
    return r.scalars().first()


async def patch_tenant_settings(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    ai_appointments_mutations: str | None = None,
) -> Tenant | None:
    """Merge known keys into tenant.settings."""
    tenant = await get_tenant(db, tenant_id)
    if not tenant:
        return None
    s = dict(tenant.settings) if isinstance(tenant.settings, dict) else {}
    if ai_appointments_mutations is not None:
        s["ai_appointments_mutations"] = normalize_ai_mutations_policy(ai_appointments_mutations)
    tenant.settings = s
    flag_modified(tenant, "settings")
    await db.flush()
    return tenant


async def list_clinics(db: AsyncSession, tenant_id: uuid.UUID):
    r = await db.execute(
        select(Clinic).where(Clinic.tenant_id == tenant_id)
    )
    return list(r.scalars().all())


async def create_clinic(db: AsyncSession, tenant_id: uuid.UUID, data: ClinicCreate) -> Clinic:
    clinic = Clinic(
        tenant_id=tenant_id,
        name=data.name,
        address=data.address,
        phone=data.phone,
    )
    db.add(clinic)
    await db.flush()
    return clinic


async def get_clinic(db: AsyncSession, clinic_id: uuid.UUID, tenant_id: uuid.UUID) -> Clinic | None:
    r = await db.execute(
        select(Clinic).where(Clinic.id == clinic_id, Clinic.tenant_id == tenant_id)
    )
    return r.scalar_one_or_none()


async def delete_clinic(db: AsyncSession, clinic_id: uuid.UUID, tenant_id: uuid.UUID) -> bool:
    clinic = await get_clinic(db, clinic_id, tenant_id)
    if not clinic:
        return False
    await db.delete(clinic)
    await db.flush()
    return True


async def create_branch(db: AsyncSession, tenant_id: uuid.UUID, data: BranchCreate) -> Branch:
    clinic = await get_clinic(db, data.clinic_id, tenant_id)
    if not clinic:
        raise NotFoundError("Clinic not found or does not belong to this tenant")
    tz = data.timezone or "UTC"
    try:
        tz = validate_timezone(tz) or "UTC"
    except ValueError:
        tz = "UTC"
    branch = Branch(
        tenant_id=tenant_id,
        clinic_id=data.clinic_id,
        name=data.name,
        address=data.address,
        timezone=tz,
        is_active=data.is_active,
    )
    db.add(branch)
    await db.flush()
    return branch


async def list_branches(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    clinic_id: uuid.UUID | None = None,
    *,
    skip: int = 0,
    limit: int = 200,
):
    q = select(Branch).where(Branch.tenant_id == tenant_id)
    if clinic_id is not None:
        q = q.where(Branch.clinic_id == clinic_id)
    q = q.offset(skip).limit(limit)
    r = await db.execute(q)
    return list(r.scalars().all())


async def get_branch(db: AsyncSession, branch_id: uuid.UUID, tenant_id: uuid.UUID) -> Branch | None:
    r = await db.execute(
        select(Branch).where(Branch.id == branch_id, Branch.tenant_id == tenant_id)
    )
    return r.scalar_one_or_none()


async def update_branch(
    db: AsyncSession, branch_id: uuid.UUID, tenant_id: uuid.UUID, *, name: str | None = None, address: str | None = None, timezone: str | None = None, is_active: bool | None = None
) -> Branch | None:
    branch = await get_branch(db, branch_id, tenant_id)
    if not branch:
        return None
    if name is not None:
        branch.name = name
    if address is not None:
        branch.address = address
    if timezone is not None:
        try:
            branch.timezone = validate_timezone(timezone) or branch.timezone
        except ValueError:
            pass
    if is_active is not None:
        branch.is_active = is_active
    await db.flush()
    return branch


async def delete_branch(db: AsyncSession, branch_id: uuid.UUID, tenant_id: uuid.UUID) -> bool:
    branch = await get_branch(db, branch_id, tenant_id)
    if not branch:
        return False
    await db.delete(branch)
    await db.flush()
    return True


async def create_doctor(db: AsyncSession, tenant_id: uuid.UUID, data: DoctorCreate) -> Doctor:
    for bid in data.branch_ids:
        branch = await get_branch(db, bid, tenant_id)
        if not branch:
            raise NotFoundError(
                f"Branch {bid} not found or does not belong to this tenant"
            )
    doctor = Doctor(
        tenant_id=tenant_id,
        full_name=data.full_name,
        specialization=data.specialization,
        is_active=data.is_active,
    )
    db.add(doctor)
    await db.flush()
    for bid in data.branch_ids:
        db.add(DoctorBranch(doctor_id=doctor.id, branch_id=bid))
    await db.flush()
    return doctor


async def list_doctors(db: AsyncSession, tenant_id: uuid.UUID, *, skip: int = 0, limit: int = 200):
    r = await db.execute(
        select(Doctor)
        .where(Doctor.tenant_id == tenant_id)
        .options(selectinload(Doctor.branches))
        .offset(skip)
        .limit(limit)
    )
    return list(r.scalars().all())


async def get_doctor(db: AsyncSession, doctor_id: uuid.UUID, tenant_id: uuid.UUID) -> Doctor | None:
    r = await db.execute(
        select(Doctor).where(Doctor.id == doctor_id, Doctor.tenant_id == tenant_id)
    )
    return r.scalar_one_or_none()


async def update_doctor(
    db: AsyncSession, doctor_id: uuid.UUID, tenant_id: uuid.UUID, *, full_name: str | None = None, specialization: str | None = None, is_active: bool | None = None
) -> Doctor | None:
    doctor = await get_doctor(db, doctor_id, tenant_id)
    if not doctor:
        return None
    if full_name is not None:
        doctor.full_name = full_name
    if specialization is not None:
        doctor.specialization = specialization
    if is_active is not None:
        doctor.is_active = is_active
    await db.flush()
    return doctor


async def delete_doctor(db: AsyncSession, doctor_id: uuid.UUID, tenant_id: uuid.UUID) -> bool:
    doctor = await get_doctor(db, doctor_id, tenant_id)
    if not doctor:
        return False
    await db.delete(doctor)
    await db.flush()
    return True


async def update_service(
    db: AsyncSession, service_id: uuid.UUID, tenant_id: uuid.UUID, *, name: str | None = None, duration_minutes: int | None = None, buffer_minutes: int | None = None, price: float | None = None, is_active: bool | None = None
) -> Service | None:
    r = await db.execute(
        select(Service).where(Service.id == service_id, Service.tenant_id == tenant_id)
    )
    service = r.scalar_one_or_none()
    if not service:
        return None
    if name is not None:
        service.name = name
    if duration_minutes is not None:
        service.duration_minutes = duration_minutes
    if buffer_minutes is not None:
        service.buffer_minutes = buffer_minutes
    if price is not None:
        service.price = price
    if is_active is not None:
        service.is_active = is_active
    await db.flush()
    return service


async def delete_service(db: AsyncSession, service_id: uuid.UUID, tenant_id: uuid.UUID) -> bool:
    r = await db.execute(
        select(Service).where(Service.id == service_id, Service.tenant_id == tenant_id)
    )
    service = r.scalar_one_or_none()
    if not service:
        return False
    await db.delete(service)
    await db.flush()
    return True


async def create_service(db: AsyncSession, tenant_id: uuid.UUID, data: ServiceCreate) -> Service:
    service = Service(
        tenant_id=tenant_id,
        name=data.name,
        duration_minutes=data.duration_minutes,
        buffer_minutes=data.buffer_minutes,
        price=data.price,
        is_active=data.is_active,
    )
    db.add(service)
    await db.flush()
    return service


async def list_services(db: AsyncSession, tenant_id: uuid.UUID, *, skip: int = 0, limit: int = 200):
    r = await db.execute(
        select(Service).where(Service.tenant_id == tenant_id).offset(skip).limit(limit)
    )
    return list(r.scalars().all())


async def get_service(db: AsyncSession, service_id: uuid.UUID, tenant_id: uuid.UUID) -> Service | None:
    r = await db.execute(
        select(Service).where(Service.id == service_id, Service.tenant_id == tenant_id)
    )
    return r.scalar_one_or_none()


async def list_service_availability(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    service_id: uuid.UUID | None = None,
    doctor_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
):
    q = (
        select(ServiceDoctorBranch)
        .join(Service, ServiceDoctorBranch.service_id == Service.id)
        .where(Service.tenant_id == tenant_id)
    )
    if service_id is not None:
        q = q.where(ServiceDoctorBranch.service_id == service_id)
    if doctor_id is not None:
        q = q.where(ServiceDoctorBranch.doctor_id == doctor_id)
    if branch_id is not None:
        q = q.where(ServiceDoctorBranch.branch_id == branch_id)
    r = await db.execute(q)
    return list(r.scalars().unique().all())


async def add_service_availability(
    db: AsyncSession, tenant_id: uuid.UUID, data: ServiceAvailabilityCreate
) -> ServiceDoctorBranch:
    service = await get_service(db, data.service_id, tenant_id)
    if not service:
        raise NotFoundError("Service not found or does not belong to this tenant")
    doctor = await get_doctor(db, data.doctor_id, tenant_id)
    if not doctor:
        raise NotFoundError("Doctor not found or does not belong to this tenant")
    branch = await get_branch(db, data.branch_id, tenant_id)
    if not branch:
        raise NotFoundError("Branch not found or does not belong to this tenant")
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
    if r.scalar_one_or_none():
        raise ConflictError("This service is already assigned to this doctor at this branch")
    link = ServiceDoctorBranch(
        service_id=data.service_id,
        doctor_id=data.doctor_id,
        branch_id=data.branch_id,
    )
    db.add(link)
    await db.flush()
    return link


async def remove_service_availability(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    service_id: uuid.UUID,
    doctor_id: uuid.UUID,
    branch_id: uuid.UUID,
) -> bool:
    q = (
        select(ServiceDoctorBranch)
        .join(Service, ServiceDoctorBranch.service_id == Service.id)
        .where(
            Service.tenant_id == tenant_id,
            ServiceDoctorBranch.service_id == service_id,
            ServiceDoctorBranch.doctor_id == doctor_id,
            ServiceDoctorBranch.branch_id == branch_id,
        )
    )
    r = await db.execute(q)
    link = r.scalar_one_or_none()
    if not link:
        return False
    await db.delete(link)
    await db.flush()
    return True


async def create_working_hours(
    db: AsyncSession, tenant_id: uuid.UUID, data: WorkingHoursCreate
) -> WorkingHours:
    if data.start_time >= data.end_time:
        raise ForbiddenError("start_time must be before end_time")
    r = await db.execute(
        select(WorkingHours).where(
            WorkingHours.tenant_id == tenant_id,
            WorkingHours.doctor_id == data.doctor_id,
            WorkingHours.branch_id == data.branch_id,
            WorkingHours.day_of_week == data.day_of_week,
        )
    )
    for existing in r.scalars().all():
        if existing.start_time < data.end_time and existing.end_time > data.start_time:
            raise ConflictError(
                "Working hours overlap with an existing entry for this doctor, branch, and day"
            )
    wh = WorkingHours(
        tenant_id=tenant_id,
        doctor_id=data.doctor_id,
        branch_id=data.branch_id,
        day_of_week=data.day_of_week,
        start_time=data.start_time,
        end_time=data.end_time,
    )
    db.add(wh)
    await db.flush()
    return wh


async def list_working_hours(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    doctor_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
):
    q = select(WorkingHours).where(WorkingHours.tenant_id == tenant_id)
    if doctor_id is not None:
        q = q.where(
            (WorkingHours.doctor_id == doctor_id) | (WorkingHours.doctor_id.is_(None))
        )
    if branch_id is not None:
        q = q.where(
            (WorkingHours.branch_id == branch_id) | (WorkingHours.branch_id.is_(None))
        )
    q = q.order_by(WorkingHours.doctor_id, WorkingHours.branch_id, WorkingHours.day_of_week, WorkingHours.start_time)
    r = await db.execute(q)
    return list(r.scalars().all())


async def delete_working_hours(
    db: AsyncSession, tenant_id: uuid.UUID, working_hours_id: uuid.UUID
) -> bool:
    r = await db.execute(
        select(WorkingHours).where(
            WorkingHours.id == working_hours_id,
            WorkingHours.tenant_id == tenant_id,
        )
    )
    wh = r.scalar_one_or_none()
    if not wh:
        return False
    await db.delete(wh)
    await db.flush()
    return True


async def create_holiday(db: AsyncSession, tenant_id: uuid.UUID, data: HolidayCreate) -> Holiday:
    h = Holiday(
        tenant_id=tenant_id,
        branch_id=data.branch_id,
        date=data.date,
        description=data.description,
    )
    db.add(h)
    await db.flush()
    return h


# --- Booking scenarios ---


async def list_scenarios(db: AsyncSession, tenant_id: uuid.UUID, *, skip: int = 0, limit: int = 200):
    r = await db.execute(
        select(BookingScenario)
        .where(BookingScenario.tenant_id == tenant_id)
        .options(selectinload(BookingScenario.steps).selectinload(ScenarioStep.service))
        .order_by(BookingScenario.sort_order, BookingScenario.name)
        .offset(skip)
        .limit(limit)
    )
    return list(r.scalars().unique().all())


async def get_scenario(
    db: AsyncSession, scenario_id: uuid.UUID, tenant_id: uuid.UUID
) -> BookingScenario | None:
    r = await db.execute(
        select(BookingScenario)
        .where(
            BookingScenario.id == scenario_id,
            BookingScenario.tenant_id == tenant_id,
        )
        .options(selectinload(BookingScenario.steps).selectinload(ScenarioStep.service))
    )
    return r.scalar_one_or_none()


async def create_scenario(
    db: AsyncSession, tenant_id: uuid.UUID, data: ScenarioCreate
) -> BookingScenario:
    if not data.steps:
        raise AppException("Должен быть хотя бы один шаг", status_code=status.HTTP_400_BAD_REQUEST)
    service_ids = [s.service_id for s in data.steps]
    if len(service_ids) != len(set(service_ids)):
        raise AppException(
            "В сценарии одна услуга не может повторяться в разных шагах",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    scenario = BookingScenario(
        tenant_id=tenant_id,
        name=data.name,
        sort_order=data.sort_order,
    )
    db.add(scenario)
    await db.flush()
    for s in data.steps:
        service = await get_service(db, s.service_id, tenant_id)
        if not service:
            raise NotFoundError(
                f"Service {s.service_id} not found or does not belong to this tenant"
            )
        step = ScenarioStep(
            scenario_id=scenario.id,
            service_id=s.service_id,
            step_order=s.step_order,
        )
        db.add(step)
    await db.flush()
    await db.refresh(scenario, ["steps"])
    return scenario


async def update_scenario(
    db: AsyncSession, scenario_id: uuid.UUID, tenant_id: uuid.UUID, data: ScenarioUpdate
) -> BookingScenario | None:
    scenario = await get_scenario(db, scenario_id, tenant_id)
    if not scenario:
        return None
    if data.name is not None:
        scenario.name = data.name
    if data.sort_order is not None:
        scenario.sort_order = data.sort_order
    if data.steps is not None:
        if len(data.steps) < 1:
            raise AppException("Должен быть хотя бы один шаг", status_code=status.HTTP_400_BAD_REQUEST)
        service_ids = [s.service_id for s in data.steps]
        if len(service_ids) != len(set(service_ids)):
            raise AppException(
                "В сценарии одна услуга не может повторяться в разных шагах",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        for step in scenario.steps:
            await db.delete(step)
        await db.flush()
        for s in data.steps:
            service = await get_service(db, s.service_id, tenant_id)
            if not service:
                raise NotFoundError(
                    f"Service {s.service_id} not found or does not belong to this tenant"
                )
            step = ScenarioStep(
                scenario_id=scenario.id,
                service_id=s.service_id,
                step_order=s.step_order,
            )
            db.add(step)
        await db.flush()
        await db.refresh(scenario, ["steps"])
    return scenario


async def delete_scenario(
    db: AsyncSession, scenario_id: uuid.UUID, tenant_id: uuid.UUID
) -> bool:
    scenario = await get_scenario(db, scenario_id, tenant_id)
    if not scenario:
        return False
    await db.delete(scenario)
    await db.flush()
    return True


def get_required_previous_services(
    scenarios: list[BookingScenario], service_id: uuid.UUID
) -> list[tuple[uuid.UUID, int]]:
    """
    For a given service_id, return list of (service_id, step_order) that must be
    completed/scheduled before this service. Uses one scenario that contains
    this service (e.g. with minimum step_order for this service).
    """
    candidates: list[tuple[BookingScenario, int]] = []
    for sc in scenarios:
        for step in sc.steps:
            if step.service_id == service_id:
                candidates.append((sc, step.step_order))
                break
    if not candidates:
        return []
    # Pick scenario where this service has the smallest step_order (earliest occurrence)
    _scenario, my_order = min(candidates, key=lambda x: x[1])
    # Find that scenario again to get steps
    for sc in scenarios:
        my_step = next((s for s in sc.steps if s.service_id == service_id), None)
        if my_step is None or my_step.step_order != my_order:
            continue
        prev_list = [(s.service_id, s.step_order) for s in sc.steps if s.step_order < my_order]
        return sorted(prev_list, key=lambda x: x[1])
    return []


async def get_required_previous_services_for_service(
    db: AsyncSession, tenant_id: uuid.UUID, service_id: uuid.UUID
) -> list[tuple[uuid.UUID, int]]:
    """Load scenarios and return required previous (service_id, step_order) for the given service (min step_order heuristic)."""
    scenarios = await list_scenarios(db, tenant_id)
    return get_required_previous_services(scenarios, service_id)


async def get_required_previous_services_for_scenario(
    db: AsyncSession, tenant_id: uuid.UUID, scenario_id: uuid.UUID, service_id: uuid.UUID
) -> list[tuple[uuid.UUID, int]]:
    """Return required previous (service_id, step_order) for this service within the given scenario only."""
    scenario = await get_scenario(db, scenario_id, tenant_id)
    if not scenario:
        return []
    for step in scenario.steps:
        if step.service_id == service_id:
            prev_list = [(s.service_id, s.step_order) for s in scenario.steps if s.step_order < step.step_order]
            return sorted(prev_list, key=lambda x: x[1])
    return []


async def get_first_scenario_containing_service(
    db: AsyncSession, tenant_id: uuid.UUID, service_id: uuid.UUID
) -> uuid.UUID | None:
    """Return the first scenario (by sort_order) that contains this service, or None."""
    scenarios = await list_scenarios(db, tenant_id)
    for sc in scenarios:
        for step in sc.steps:
            if step.service_id == service_id:
                return sc.id
    return None


async def client_has_service_completed_or_scheduled(
    db: AsyncSession, tenant_id: uuid.UUID, client_id: uuid.UUID, service_id: uuid.UUID
) -> bool:
    """True if client has at least one appointment for this service with status != CANCELLED and not deleted."""
    r = await db.execute(
        select(Appointment).where(
            Appointment.tenant_id == tenant_id,
            Appointment.client_id == client_id,
            Appointment.service_id == service_id,
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.deleted_at.is_(None),
        ).limit(1)
    )
    return r.scalar_one_or_none() is not None


# --- ScheduleTemplate CRUD ---


async def list_schedule_templates(db: AsyncSession, tenant_id: uuid.UUID) -> list[ScheduleTemplate]:
    r = await db.execute(
        select(ScheduleTemplate)
        .where(ScheduleTemplate.tenant_id == tenant_id)
        .order_by(ScheduleTemplate.name)
    )
    return list(r.scalars().all())


async def create_schedule_template(
    db: AsyncSession, tenant_id: uuid.UUID, data: ScheduleTemplateCreate
) -> ScheduleTemplate:
    tpl = ScheduleTemplate(
        tenant_id=tenant_id,
        name=data.name,
        description=data.description,
        config=data.config,
    )
    db.add(tpl)
    await db.flush()
    return tpl


async def delete_schedule_template(
    db: AsyncSession, template_id: uuid.UUID, tenant_id: uuid.UUID
) -> bool:
    r = await db.execute(
        select(ScheduleTemplate).where(
            ScheduleTemplate.id == template_id,
            ScheduleTemplate.tenant_id == tenant_id,
        )
    )
    tpl = r.scalar_one_or_none()
    if not tpl:
        return False
    await db.delete(tpl)
    await db.flush()
    return True
