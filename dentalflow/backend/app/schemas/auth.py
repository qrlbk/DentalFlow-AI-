from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, field_validator


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterClinicRequest(BaseModel):
    clinic_name: str
    admin_email: EmailStr
    admin_password: str
    admin_full_name: str

    @field_validator("admin_password")
    @classmethod
    def password_max_length(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes")
        return v


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def password_max_length(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes")
        return v


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


class UserResponse(BaseModel):
    id: UUID
    email: str
    role: str
    tenant_id: UUID | None
    branch_id: UUID | None
    is_active: bool
    ban_until: datetime | None = None
    ban_reason: str | None = None

    class Config:
        from_attributes = True
