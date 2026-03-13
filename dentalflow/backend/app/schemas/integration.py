from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class IntegrationCreate(BaseModel):
    provider: str
    config: dict


class IntegrationResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    provider: str
    status: str | None
    last_sync_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True
