from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    role: str
    branch_id: UUID | None = None

    @field_validator("password")
    @classmethod
    def password_max_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes")
        return v

    @field_validator("role")
    @classmethod
    def tenant_roles_only(cls, v: str) -> str:
        if (v or "").strip().lower() == "superadmin":
            raise ValueError("superadmin cannot be created via tenant API")
        return v


class UserUpdate(BaseModel):
    role: str | None = None
    branch_id: UUID | None = None
    is_active: bool | None = None


class UserBanRequest(BaseModel):
    """
    If `ban_until` is null, user is banned forever (until unban).
    `ban_reason` is required for auditability.
    """

    ban_until: datetime | None = None
    ban_reason: str = Field(min_length=1, max_length=255)


class UserResponse(BaseModel):
    id: UUID
    tenant_id: UUID | None
    email: str
    role: str
    branch_id: UUID | None
    is_active: bool
    ban_until: datetime | None = None
    ban_reason: str | None = None

    class Config:
        from_attributes = True
