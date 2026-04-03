from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class IntegrationStatusEnum(str, Enum):
    NOT_CONFIGURED = "not_configured"
    PENDING = "pending"
    ACTIVE = "active"
    ERROR = "error"
    DISABLED = "disabled"


class WhatsAppIntegrationConfig(BaseModel):
    phone_number_id: str = Field(min_length=5, max_length=64)
    access_token: str = Field(min_length=10, max_length=4096)
    waba_id: str | None = Field(default=None, max_length=64)
    business_id: str | None = Field(default=None, max_length=64)

    @field_validator("phone_number_id")
    @classmethod
    def validate_phone_number_id(cls, v: str) -> str:
        vv = v.strip()
        if not vv.isdigit():
            raise ValueError("phone_number_id must contain only digits")
        return vv

    @field_validator("access_token")
    @classmethod
    def validate_access_token(cls, v: str) -> str:
        vv = v.strip()
        if not vv:
            raise ValueError("access_token is required")
        return vv


class TelegramIntegrationConfig(BaseModel):
    bot_token: str = Field(min_length=20, max_length=4096)
    bot_username: str | None = Field(default=None, max_length=128)

    @field_validator("bot_token")
    @classmethod
    def validate_bot_token(cls, v: str) -> str:
        vv = v.strip()
        import re

        if not re.match(r"^\d+:[A-Za-z0-9_-]{20,}$", vv):
            raise ValueError("invalid telegram bot_token format")
        return vv

    @field_validator("bot_username")
    @classmethod
    def normalize_username(cls, v: str | None) -> str | None:
        if v is None:
            return None
        vv = v.strip().lstrip("@")
        return vv or None


class IntegrationUpsert(BaseModel):
    provider: str
    config: dict


class IntegrationCreate(IntegrationUpsert):
    pass


class IntegrationResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    provider: str
    status: str | None
    last_sync_at: datetime | None
    last_error: str | None = None
    last_checked_at: datetime | None = None
    last_inbound_at: datetime | None = None
    last_outbound_at: datetime | None = None
    webhook_status: str | None = None
    webhook_verified_at: datetime | None = None
    config: dict | None = None
    created_at: datetime

    class Config:
        from_attributes = True

