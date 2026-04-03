from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AuditLogResponse(BaseModel):
    id: UUID
    tenant_id: UUID | None
    user_id: UUID | None
    action: str
    entity_type: str | None
    entity_id: UUID | None
    old_value: dict | None
    new_value: dict | None
    ip_address: str | None
    created_at: datetime

    class Config:
        from_attributes = True
