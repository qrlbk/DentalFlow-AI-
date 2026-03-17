from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class MessageCreate(BaseModel):
    text: str


class MessageResponse(BaseModel):
    id: UUID
    conversation_id: UUID
    sender_type: str
    text: str
    language: str | None
    delivery_status: str | None
    created_at: datetime

    class Config:
        from_attributes = True


class ConversationResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    client_id: UUID
    channel: str
    assigned_user_id: UUID | None
    status: str
    ai_mode: bool
    priority: int
    last_message_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True


class ConversationStatusUpdate(BaseModel):
    status: str
    assigned_user_id: UUID | None = None
    lost_lead_reason: str | None = None  # Required when status=lost (e.g. no_reply, no_slots_fit)
