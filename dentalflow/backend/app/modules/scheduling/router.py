from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_tenant_access, get_current_user_branch_id
from app.core.permissions import require_permission
from app.core.audit import log as audit_log, get_client_ip
from app.schemas.scheduling import (
    AppointmentCancel,
    AppointmentCreate,
    AppointmentReschedule,
    AppointmentResponse,
    SlotResponse,
)
from app.modules.scheduling.service import (
    get_available_slots,
    create_appointment,
    get_appointment,
    list_appointments,
    cancel_appointment,
    confirm_appointment,
    complete_appointment,
    mark_no_show,
    reschedule_appointment,
)
from app.core.exceptions import NotFoundError, ForbiddenError
from app.modules.automation.service import create_runs_for_cancelled_appointment
from app.workers.followup import run_followup_automation

router = APIRouter()


@router.get("", response_model=list[AppointmentResponse])
async def list_appointments_route(
    doctor_id: UUID | None = Query(None),
    branch_id: UUID | None = Query(None),
    client_id: UUID | None = Query(None),
    status: str | None = Query(None),
    from_date: datetime | None = Query(None),
    to_date: datetime | None = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    token_branch_id: str | None = Depends(get_current_user_branch_id),
):
    _user_id, tenant_id = user_id_and_tenant
    if token_branch_id and branch_id is not None and str(branch_id) != str(token_branch_id):
        raise ForbiddenError("Branch scope: cannot access another branch")
    effective_branch_id = branch_id
    if effective_branch_id is None and token_branch_id:
        try:
            effective_branch_id = UUID(token_branch_id)
        except (ValueError, TypeError):
            pass
    items = await list_appointments(
        db, UUID(tenant_id),
        doctor_id=doctor_id,
        branch_id=effective_branch_id,
        client_id=client_id,
        status=status,
        from_date=from_date,
        to_date=to_date,
        page=page,
        size=size,
    )
    return [AppointmentResponse.model_validate(a) for a in items]


@router.get("/slots", response_model=list[SlotResponse])
async def list_slots_route(
    doctor_id: UUID | None = None,
    branch_id: UUID | None = None,
    service_id: UUID | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    slots = await get_available_slots(
        db, UUID(tenant_id),
        doctor_id=doctor_id,
        branch_id=branch_id,
        service_id=service_id,
        from_date=from_date,
        to_date=to_date,
    )
    return slots


@router.post("", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
async def create_appointment_route(
    data: AppointmentCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    user_id, tenant_id = user_id_and_tenant
    appt = await create_appointment(db, UUID(tenant_id), UUID(user_id), data)
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id),
        action="appointment.create",
        entity_type="appointment",
        entity_id=appt.id,
        new_value=AppointmentResponse.model_validate(appt).model_dump(mode="json"),
        ip_address=get_client_ip(request),
    )
    return AppointmentResponse.model_validate(appt)


@router.get("/{appointment_id}", response_model=AppointmentResponse)
async def get_appointment_route(
    appointment_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    appt = await get_appointment(db, appointment_id, tenant_id)
    if not appt:
        raise NotFoundError("Appointment not found")
    return AppointmentResponse.model_validate(appt)


@router.patch("/{appointment_id}/reschedule", response_model=AppointmentResponse)
async def reschedule_appointment_route(
    appointment_id: UUID,
    data: AppointmentReschedule,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:appointments")),
):
    user_id, tenant_id = user_id_and_tenant
    existing = await get_appointment(db, appointment_id, UUID(tenant_id))
    appt = await reschedule_appointment(db, UUID(tenant_id), appointment_id, data)
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id),
        action="appointment.reschedule",
        entity_type="appointment",
        entity_id=appt.id,
        old_value=AppointmentResponse.model_validate(existing).model_dump(mode="json") if existing else None,
        new_value=AppointmentResponse.model_validate(appt).model_dump(mode="json"),
        ip_address=get_client_ip(request),
    )
    return AppointmentResponse.model_validate(appt)


@router.patch("/{appointment_id}/cancel", response_model=AppointmentResponse)
async def cancel_appointment_route(
    appointment_id: UUID,
    data: AppointmentCancel,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:appointments")),
):
    user_id, tenant_id = user_id_and_tenant
    existing = await get_appointment(db, appointment_id, tenant_id)
    appt = await cancel_appointment(db, appointment_id, tenant_id, data.reason)
    if not appt:
        raise NotFoundError("Appointment not found")
    runs = await create_runs_for_cancelled_appointment(db, UUID(tenant_id), appt.client_id)
    for run in runs:
        run_followup_automation.delay(str(run.id), tenant_id)
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id),
        action="appointment.cancel",
        entity_type="appointment",
        entity_id=appt.id,
        old_value=AppointmentResponse.model_validate(existing).model_dump(mode="json") if existing else None,
        new_value=AppointmentResponse.model_validate(appt).model_dump(mode="json"),
        ip_address=get_client_ip(request),
    )
    return AppointmentResponse.model_validate(appt)


@router.patch("/{appointment_id}/confirm", response_model=AppointmentResponse)
async def confirm_appointment_route(
    appointment_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:appointments")),
):
    user_id, tenant_id = user_id_and_tenant
    existing = await get_appointment(db, appointment_id, tenant_id)
    appt = await confirm_appointment(db, appointment_id, tenant_id)
    if not appt:
        raise NotFoundError("Appointment not found")
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id),
        action="appointment.confirm",
        entity_type="appointment",
        entity_id=appt.id,
        old_value=AppointmentResponse.model_validate(existing).model_dump(mode="json") if existing else None,
        new_value=AppointmentResponse.model_validate(appt).model_dump(mode="json"),
        ip_address=get_client_ip(request),
    )
    return AppointmentResponse.model_validate(appt)


@router.patch("/{appointment_id}/complete", response_model=AppointmentResponse)
async def complete_appointment_route(
    appointment_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:appointments")),
):
    user_id, tenant_id = user_id_and_tenant
    existing = await get_appointment(db, appointment_id, tenant_id)
    appt = await complete_appointment(db, appointment_id, tenant_id)
    if not appt:
        raise NotFoundError("Appointment not found")
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id),
        action="appointment.complete",
        entity_type="appointment",
        entity_id=appt.id,
        old_value=AppointmentResponse.model_validate(existing).model_dump(mode="json") if existing else None,
        new_value=AppointmentResponse.model_validate(appt).model_dump(mode="json"),
        ip_address=get_client_ip(request),
    )
    return AppointmentResponse.model_validate(appt)


@router.patch("/{appointment_id}/no-show", response_model=AppointmentResponse)
async def mark_no_show_route(
    appointment_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:appointments")),
):
    user_id, tenant_id = user_id_and_tenant
    existing = await get_appointment(db, appointment_id, tenant_id)
    appt = await mark_no_show(db, appointment_id, tenant_id)
    if not appt:
        raise NotFoundError("Appointment not found")
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id),
        action="appointment.no_show",
        entity_type="appointment",
        entity_id=appt.id,
        old_value=AppointmentResponse.model_validate(existing).model_dump(mode="json") if existing else None,
        new_value=AppointmentResponse.model_validate(appt).model_dump(mode="json"),
        ip_address=get_client_ip(request),
    )
    return AppointmentResponse.model_validate(appt)
