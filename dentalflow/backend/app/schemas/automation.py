from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AutomationCreate(BaseModel):
    scenario_type: str
    config: dict | None = None
    is_active: bool = True


class AutomationResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    scenario_type: str
    config: dict | None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class AutomationRunResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    automation_id: UUID
    conversation_id: UUID
    status: str
    started_at: datetime
    completed_at: datetime | None

    class Config:
        from_attributes = True
