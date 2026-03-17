from uuid import UUID

from pydantic import BaseModel, EmailStr


class ClientCreate(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    email: str | None = None
    language: str | None = None
    preferred_branch_id: UUID | None = None
    source_channel: str | None = None


class ClientUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    email: str | None = None
    language: str | None = None
    preferred_branch_id: UUID | None = None
    status: str | None = None
    notes: str | None = None


class ClientMergeRequest(BaseModel):
    duplicate_client_id: UUID
    confirmed: bool = False  # Must be True to perform merge (manual confirm only)


class ClientResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    full_name: str | None
    phone: str | None
    email: str | None
    language: str | None
    source_channel: str | None
    status: str
    preferred_branch_id: UUID | None
    ai_summary: str | None
    notes: str | None

    class Config:
        from_attributes = True


class TagCreate(BaseModel):
    name: str
    color: str | None = None


class TagResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    color: str | None

    class Config:
        from_attributes = True
