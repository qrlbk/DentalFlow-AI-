from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_tenant_access
from app.core.permissions import require_permission
from app.core.audit import log as audit_log, get_client_ip
from app.schemas.tenant import (
    TenantResponse,
    TenantSettingsPatch,
    ClinicCreate,
    ClinicResponse,
    BranchCreate,
    BranchUpdate,
    BranchResponse,
    DoctorCreate,
    DoctorUpdate,
    DoctorResponse,
    ServiceCreate,
    ServiceUpdate,
    ServiceResponse,
    ServiceAvailabilityCreate,
    ServiceAvailabilityResponse,
    WorkingHoursCreate,
    WorkingHoursResponse,
    HolidayCreate,
    ScenarioCreate,
    ScenarioUpdate,
    ScenarioResponse,
    ScheduleTemplateCreate,
    ScheduleTemplateResponse,
)
from app.modules.tenant.service import (
    get_tenant,
    patch_tenant_settings,
    list_clinics,
    create_clinic,
    get_clinic,
    delete_clinic,
    list_branches,
    create_branch,
    get_branch,
    update_branch,
    delete_branch,
    list_doctors,
    create_doctor,
    get_doctor,
    update_doctor,
    delete_doctor,
    list_services,
    create_service,
    update_service,
    delete_service,
    list_service_availability,
    add_service_availability,
    remove_service_availability,
    create_working_hours,
    list_working_hours,
    delete_working_hours,
    create_holiday,
    list_scenarios,
    get_scenario,
    create_scenario,
    update_scenario,
    delete_scenario,
    list_schedule_templates,
    create_schedule_template,
    delete_schedule_template,
)

router = APIRouter()


# Tenants (current tenant info)
@router.get("/tenants/me", response_model=TenantResponse)
async def get_current_tenant(
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    tenant = await get_tenant(db, UUID(tenant_id))
    if not tenant:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Tenant not found")
    settings = tenant.settings if isinstance(tenant.settings, dict) else {}
    ai_mut = settings.get("ai_appointments_mutations")
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        slug=tenant.slug,
        plan=tenant.plan.value,
        is_active=tenant.is_active,
        ai_appointments_mutations=str(ai_mut) if ai_mut is not None else None,
    )


@router.patch("/tenants/me/settings", response_model=TenantResponse)
async def patch_current_tenant_settings(
    data: TenantSettingsPatch,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    updates = data.model_dump(exclude_unset=True)
    if "ai_appointments_mutations" in updates:
        tenant = await patch_tenant_settings(
            db,
            UUID(tenant_id),
            ai_appointments_mutations=updates["ai_appointments_mutations"],
        )
    else:
        tenant = await get_tenant(db, UUID(tenant_id))
    if not tenant:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Tenant not found")
    settings = tenant.settings if isinstance(tenant.settings, dict) else {}
    ai_mut = settings.get("ai_appointments_mutations")
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        slug=tenant.slug,
        plan=tenant.plan.value,
        is_active=tenant.is_active,
        ai_appointments_mutations=str(ai_mut) if ai_mut is not None else None,
    )


# Clinics
@router.get("/clinics", response_model=list[ClinicResponse])
async def list_clinics_route(
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    items = await list_clinics(db, UUID(tenant_id))
    return [ClinicResponse.model_validate(c) for c in items]


@router.post("/clinics", response_model=ClinicResponse, status_code=status.HTTP_201_CREATED)
async def create_clinic_route(
    data: ClinicCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    _user_id, tenant_id = user_id_and_tenant
    clinic = await create_clinic(db, UUID(tenant_id), data)
    return ClinicResponse.model_validate(clinic)


@router.delete("/clinics/{clinic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_clinic_route(
    clinic_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    user_id, tenant_id = user_id_and_tenant
    removed = await delete_clinic(db, clinic_id, UUID(tenant_id))
    if not removed:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Clinic not found")
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id),
        action="clinic.delete",
        entity_type="clinic",
        entity_id=clinic_id,
        ip_address=get_client_ip(request),
    )


# Branches
@router.get("/branches", response_model=list[BranchResponse])
async def list_branches_route(
    clinic_id: UUID | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    items = await list_branches(db, UUID(tenant_id), clinic_id, skip=skip, limit=limit)
    return [BranchResponse.model_validate(b) for b in items]


@router.post("/branches", response_model=BranchResponse, status_code=status.HTTP_201_CREATED)
async def create_branch_route(
    data: BranchCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    _user_id, tenant_id = user_id_and_tenant
    branch = await create_branch(db, UUID(tenant_id), data)
    return BranchResponse.model_validate(branch)


@router.patch("/branches/{branch_id}", response_model=BranchResponse)
async def update_branch_route(
    branch_id: UUID,
    data: BranchUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    user_id, tenant_id = user_id_and_tenant
    branch = await update_branch(
        db, branch_id, UUID(tenant_id),
        name=data.name, address=data.address, timezone=data.timezone, is_active=data.is_active,
    )
    if not branch:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Branch not found")
    await audit_log(db, tenant_id=UUID(tenant_id), user_id=UUID(user_id), action="branch.update", entity_type="branch", entity_id=branch_id, ip_address=get_client_ip(request))
    return BranchResponse.model_validate(branch)


@router.delete("/branches/{branch_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_branch_route(
    branch_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    user_id, tenant_id = user_id_and_tenant
    removed = await delete_branch(db, branch_id, UUID(tenant_id))
    if not removed:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Branch not found")
    await audit_log(db, tenant_id=UUID(tenant_id), user_id=UUID(user_id), action="branch.delete", entity_type="branch", entity_id=branch_id, ip_address=get_client_ip(request))


# Doctors
@router.get("/doctors", response_model=list[DoctorResponse])
async def list_doctors_route(
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    items = await list_doctors(db, UUID(tenant_id), skip=skip, limit=limit)
    return [DoctorResponse.model_validate(d) for d in items]


@router.post("/doctors", response_model=DoctorResponse, status_code=status.HTTP_201_CREATED)
async def create_doctor_route(
    data: DoctorCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    _user_id, tenant_id = user_id_and_tenant
    doctor = await create_doctor(db, UUID(tenant_id), data)
    return DoctorResponse.model_validate(doctor)


@router.patch("/doctors/{doctor_id}", response_model=DoctorResponse)
async def update_doctor_route(
    doctor_id: UUID,
    data: DoctorUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    user_id, tenant_id = user_id_and_tenant
    doctor = await update_doctor(
        db, doctor_id, UUID(tenant_id),
        full_name=data.full_name, specialization=data.specialization, is_active=data.is_active,
    )
    if not doctor:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Doctor not found")
    await audit_log(db, tenant_id=UUID(tenant_id), user_id=UUID(user_id), action="doctor.update", entity_type="doctor", entity_id=doctor_id, ip_address=get_client_ip(request))
    return DoctorResponse.model_validate(doctor)


@router.delete("/doctors/{doctor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_doctor_route(
    doctor_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    user_id, tenant_id = user_id_and_tenant
    removed = await delete_doctor(db, doctor_id, UUID(tenant_id))
    if not removed:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Doctor not found")
    await audit_log(db, tenant_id=UUID(tenant_id), user_id=UUID(user_id), action="doctor.delete", entity_type="doctor", entity_id=doctor_id, ip_address=get_client_ip(request))


# Services
@router.get("/services", response_model=list[ServiceResponse])
async def list_services_route(
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    items = await list_services(db, UUID(tenant_id), skip=skip, limit=limit)
    return [ServiceResponse.model_validate(s) for s in items]


@router.post("/services", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
async def create_service_route(
    data: ServiceCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    _user_id, tenant_id = user_id_and_tenant
    service = await create_service(db, UUID(tenant_id), data)
    return ServiceResponse.model_validate(service)


@router.patch("/services/{service_id}", response_model=ServiceResponse)
async def update_service_route(
    service_id: UUID,
    data: ServiceUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    user_id, tenant_id = user_id_and_tenant
    service = await update_service(
        db, service_id, UUID(tenant_id),
        name=data.name, duration_minutes=data.duration_minutes, buffer_minutes=data.buffer_minutes, price=data.price, is_active=data.is_active,
    )
    if not service:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Service not found")
    await audit_log(db, tenant_id=UUID(tenant_id), user_id=UUID(user_id), action="service.update", entity_type="service", entity_id=service_id, ip_address=get_client_ip(request))
    return ServiceResponse.model_validate(service)


@router.delete("/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_service_route(
    service_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    user_id, tenant_id = user_id_and_tenant
    removed = await delete_service(db, service_id, UUID(tenant_id))
    if not removed:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Service not found")
    await audit_log(db, tenant_id=UUID(tenant_id), user_id=UUID(user_id), action="service.delete", entity_type="service", entity_id=service_id, ip_address=get_client_ip(request))


# Service availability (service–doctor–branch)
@router.get(
    "/service-availability",
    response_model=list[ServiceAvailabilityResponse],
)
async def list_service_availability_route(
    service_id: UUID | None = None,
    doctor_id: UUID | None = None,
    branch_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    items = await list_service_availability(
        db, UUID(tenant_id), service_id, doctor_id, branch_id
    )
    return [ServiceAvailabilityResponse.model_validate(x) for x in items]


@router.post(
    "/service-availability",
    response_model=ServiceAvailabilityResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_service_availability_route(
    data: ServiceAvailabilityCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    user_id, tenant_id = user_id_and_tenant
    link = await add_service_availability(db, UUID(tenant_id), data)
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id) if user_id else None,
        action="service_availability_added",
        entity_type="service_availability",
        new_value={"service_id": str(data.service_id), "doctor_id": str(data.doctor_id), "branch_id": str(data.branch_id)},
        ip_address=get_client_ip(request),
    )
    return ServiceAvailabilityResponse.model_validate(link)


@router.delete("/service-availability/{service_id}/{doctor_id}/{branch_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_service_availability_route(
    service_id: UUID,
    doctor_id: UUID,
    branch_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    user_id, tenant_id = user_id_and_tenant
    removed = await remove_service_availability(db, UUID(tenant_id), service_id, doctor_id, branch_id)
    if not removed:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Service availability link not found")
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id) if user_id else None,
        action="service_availability_removed",
        entity_type="service_availability",
        old_value={"service_id": str(service_id), "doctor_id": str(doctor_id), "branch_id": str(branch_id)},
        ip_address=get_client_ip(request),
    )


# Working hours & holidays
@router.get("/working-hours", response_model=list[WorkingHoursResponse])
async def list_working_hours_route(
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    doctor_id: UUID | None = Query(None),
    branch_id: UUID | None = Query(None),
):
    _user_id, tenant_id = user_id_and_tenant
    items = await list_working_hours(db, UUID(tenant_id), doctor_id=doctor_id, branch_id=branch_id)
    return [WorkingHoursResponse.model_validate(wh) for wh in items]


@router.post("/working-hours", status_code=status.HTTP_201_CREATED)
async def create_working_hours_route(
    data: WorkingHoursCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    _user_id, tenant_id = user_id_and_tenant
    wh = await create_working_hours(db, UUID(tenant_id), data)
    return {"id": str(wh.id)}


@router.delete("/working-hours/{working_hours_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_working_hours_route(
    working_hours_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    _user_id, tenant_id = user_id_and_tenant
    removed = await delete_working_hours(db, UUID(tenant_id), working_hours_id)
    if not removed:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Working hours not found")


@router.post("/holidays", status_code=status.HTTP_201_CREATED)
async def create_holiday_route(
    data: HolidayCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    _user_id, tenant_id = user_id_and_tenant
    h = await create_holiday(db, UUID(tenant_id), data)
    return {"id": str(h.id)}


# Booking scenarios
@router.get("/scenarios", response_model=list[ScenarioResponse])
async def list_scenarios_route(
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    items = await list_scenarios(db, UUID(tenant_id), skip=skip, limit=limit)
    return [ScenarioResponse.model_validate(s) for s in items]


@router.post("/scenarios", response_model=ScenarioResponse, status_code=status.HTTP_201_CREATED)
async def create_scenario_route(
    data: ScenarioCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    _user_id, tenant_id = user_id_and_tenant
    scenario = await create_scenario(db, UUID(tenant_id), data)
    return ScenarioResponse.model_validate(scenario)


@router.patch("/scenarios/{scenario_id}", response_model=ScenarioResponse)
async def update_scenario_route(
    scenario_id: UUID,
    data: ScenarioUpdate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    _user_id, tenant_id = user_id_and_tenant
    scenario = await update_scenario(db, scenario_id, UUID(tenant_id), data)
    if not scenario:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Scenario not found")
    return ScenarioResponse.model_validate(scenario)


@router.delete("/scenarios/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scenario_route(
    scenario_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    _user_id, tenant_id = user_id_and_tenant
    removed = await delete_scenario(db, scenario_id, UUID(tenant_id))
    if not removed:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Scenario not found")


# --- Schedule Templates ---


@router.get("/schedule-templates", response_model=list[ScheduleTemplateResponse])
async def list_schedule_templates_route(
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    items = await list_schedule_templates(db, UUID(tenant_id))
    return [ScheduleTemplateResponse.model_validate(t) for t in items]


@router.post("/schedule-templates", response_model=ScheduleTemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_schedule_template_route(
    data: ScheduleTemplateCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    _user_id, tenant_id = user_id_and_tenant
    tpl = await create_schedule_template(db, UUID(tenant_id), data)
    return ScheduleTemplateResponse.model_validate(tpl)


@router.delete("/schedule-templates/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schedule_template_route(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    _user_id, tenant_id = user_id_and_tenant
    removed = await delete_schedule_template(db, template_id, UUID(tenant_id))
    if not removed:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Schedule template not found")
