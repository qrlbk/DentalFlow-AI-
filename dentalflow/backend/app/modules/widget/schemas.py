from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class WidgetInitRequest(BaseModel):
    tenant_slug: str
    session_token: str | None = None  # If present, reuse existing session instead of creating new client


class WidgetInitResponse(BaseModel):
    session_token: str
    clinic_name: str
    welcome_message: str


class WidgetSendMessageRequest(BaseModel):
    session_token: str
    text: str


class WidgetMessageResponse(BaseModel):
    id: UUID
    conversation_id: UUID
    sender_type: str
    text: str
    created_at: datetime

    class Config:
        from_attributes = True


class WidgetSendMessageResponse(BaseModel):
    message_id: UUID
    ai_response: str | None = None
    status: str  # "ai" | "escalated" | "human"


class WidgetStatusResponse(BaseModel):
    status: str  # "ai" | "human" | "escalated"
    typing: bool = False


class WidgetTranscribeResponse(BaseModel):
    text: str
