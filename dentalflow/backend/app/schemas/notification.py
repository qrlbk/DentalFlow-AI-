from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class ReminderCreate(BaseModel):
    appointment_id: UUID
    type: str
    scheduled_at: datetime
    channel: str | None = None


class ReminderResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    appointment_id: UUID
    type: str
    scheduled_at: datetime
    sent_at: datetime | None
    status: str
    channel: str | None

    class Config:
        from_attributes = True
