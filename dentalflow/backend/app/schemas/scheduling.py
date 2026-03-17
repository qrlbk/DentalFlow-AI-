from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AppointmentCreate(BaseModel):
    client_id: UUID
    doctor_id: UUID
    branch_id: UUID
    service_id: UUID
    start_at: datetime
    scenario_id: UUID | None = None
    idempotency_key: str | None = None
    source: str | None = None


class AppointmentReschedule(BaseModel):
    start_at: datetime


class AppointmentUpdate(BaseModel):
    start_at: datetime | None = None
    end_at: datetime | None = None
    status: str | None = None


class AppointmentResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    client_id: UUID
    doctor_id: UUID
    branch_id: UUID
    service_id: UUID
    start_at: datetime
    end_at: datetime
    status: str
    source: str | None
    created_by: UUID | None
    created_at: datetime

    class Config:
        from_attributes = True


class SlotResponse(BaseModel):
    start_at: datetime
    end_at: datetime
    doctor_id: UUID
    branch_id: UUID
