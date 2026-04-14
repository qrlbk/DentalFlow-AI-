"""create_appointment: new rows are confirmed and emit booking analytics."""
import uuid
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import select

from app.models.analytics import AnalyticsEvent
from app.models.client import Client
from app.models.enums import AppointmentStatus, ClientStatus, TenantPlan
from app.models.tenant import (
    Branch,
    Clinic,
    Doctor,
    DoctorBranch,
    Service,
    ServiceDoctorBranch,
    Tenant,
)
from app.modules.scheduling.service import create_appointment
from app.schemas.scheduling import AppointmentCreate


@pytest.mark.asyncio
async def test_create_appointment_is_confirmed_and_emits_events(db_session):
    tenant_id = uuid.uuid4()
    slug = f"sched-test-{tenant_id.hex[:12]}"
    tenant = Tenant(id=tenant_id, name="SchedT", slug=slug, plan=TenantPlan.BASIC, is_active=True)
    db_session.add(tenant)
    clinic = Clinic(id=uuid.uuid4(), tenant_id=tenant_id, name="C1")
    db_session.add(clinic)
    branch = Branch(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        clinic_id=clinic.id,
        name="B1",
        timezone="UTC",
        is_active=True,
    )
    db_session.add(branch)
    doctor = Doctor(id=uuid.uuid4(), tenant_id=tenant_id, full_name="Dr X", is_active=True)
    db_session.add(doctor)
    service = Service(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="S1",
        duration_minutes=30,
        buffer_minutes=0,
        is_active=True,
        is_standalone=True,
    )
    db_session.add(service)
    db_session.add(DoctorBranch(doctor_id=doctor.id, branch_id=branch.id))
    db_session.add(ServiceDoctorBranch(service_id=service.id, doctor_id=doctor.id, branch_id=branch.id))
    client = Client(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        full_name="Pat",
        status=ClientStatus.LEAD,
    )
    db_session.add(client)
    await db_session.flush()

    start_at = datetime(2031, 6, 15, 10, 0, 0)
    data = AppointmentCreate(
        client_id=client.id,
        doctor_id=doctor.id,
        branch_id=branch.id,
        service_id=service.id,
        start_at=start_at,
    )
    with patch("app.modules.scheduling.service.send_booking_confirmation"):
        appt = await create_appointment(db_session, tenant_id, None, data)

    assert appt.status == AppointmentStatus.CONFIRMED

    r = await db_session.execute(
        select(AnalyticsEvent).where(
            AnalyticsEvent.tenant_id == tenant_id,
            AnalyticsEvent.entity_id == appt.id,
        )
    )
    types = {e.event_type for e in r.scalars().all()}
    assert "appointment_created" in types
    assert "appointment_confirmed" in types
