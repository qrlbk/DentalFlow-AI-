from uuid import UUID

from pydantic import BaseModel


class KnowledgeBaseItemCreate(BaseModel):
    category: str | None = None
    question: str
    answer: str
    language: str | None = None


class KnowledgeBaseItemUpdate(BaseModel):
    category: str | None = None
    question: str | None = None
    answer: str | None = None
    language: str | None = None


class KnowledgeBaseItemResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    category: str | None
    question: str
    answer: str
    language: str | None

    class Config:
        from_attributes = True
