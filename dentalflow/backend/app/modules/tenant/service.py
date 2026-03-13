import uuid
from datetime import date, time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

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
)
from app.schemas.tenant import (
    ClinicCreate,
    BranchCreate,
    DoctorCreate,
    ServiceCreate,
    ServiceAvailabilityCreate,
    WorkingHoursCreate,
    HolidayCreate,
)
from app.core.exceptions import NotFoundError, ForbiddenError, ConflictError


async def get_tenant(db: AsyncSession, tenant_id: uuid.UUID) -> Tenant | None:
    r = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    return r.scalar_one_or_none()


async def get_tenant_by_slug(db: AsyncSession, slug: str) -> Tenant | None:
    r = await db.execute(
        select(Tenant).where(Tenant.slug == slug, Tenant.is_active == True)
    )
    return r.scalar_one_or_none()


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


async def create_branch(db: AsyncSession, tenant_id: uuid.UUID, data: BranchCreate) -> Branch:
    clinic = await get_clinic(db, data.clinic_id, tenant_id)
    if not clinic:
        raise NotFoundError("Clinic not found or does not belong to this tenant")
    branch = Branch(
        tenant_id=tenant_id,
        clinic_id=data.clinic_id,
        name=data.name,
        address=data.address,
        timezone=data.timezone,
        is_active=data.is_active,
    )
    db.add(branch)
    await db.flush()
    return branch


async def list_branches(db: AsyncSession, tenant_id: uuid.UUID, clinic_id: uuid.UUID | None = None):
    q = select(Branch).where(Branch.tenant_id == tenant_id)
    if clinic_id is not None:
        q = q.where(Branch.clinic_id == clinic_id)
    r = await db.execute(q)
    return list(r.scalars().all())


async def get_branch(db: AsyncSession, branch_id: uuid.UUID, tenant_id: uuid.UUID) -> Branch | None:
    r = await db.execute(
        select(Branch).where(Branch.id == branch_id, Branch.tenant_id == tenant_id)
    )
    return r.scalar_one_or_none()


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


async def list_doctors(db: AsyncSession, tenant_id: uuid.UUID):
    r = await db.execute(
        select(Doctor).where(Doctor.tenant_id == tenant_id).options(selectinload(Doctor.branches))
    )
    return list(r.scalars().all())


async def get_doctor(db: AsyncSession, doctor_id: uuid.UUID, tenant_id: uuid.UUID) -> Doctor | None:
    r = await db.execute(
        select(Doctor).where(Doctor.id == doctor_id, Doctor.tenant_id == tenant_id)
    )
    return r.scalar_one_or_none()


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


async def list_services(db: AsyncSession, tenant_id: uuid.UUID):
    r = await db.execute(select(Service).where(Service.tenant_id == tenant_id))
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
