from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_tenant_access
from app.schemas.ai import AIClassificationResponse, AISummaryResponse
from app.modules.ai.service import classify_message, generate_summary, chat_completion
from app.modules.ai.context import build_ai_context

router = APIRouter()


class ClassifyRequest(BaseModel):
    text: str = Field(..., max_length=5000)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., max_length=5000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(..., max_length=50)


class ChatResponse(BaseModel):
    reply: str | None


@router.post("/classify", response_model=AIClassificationResponse)
async def classify_route(
    data: ClassifyRequest,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    tenant_context = await build_ai_context(db, UUID(tenant_id), include_catalog=True, include_kb=True)
    return await classify_message(data.text, tenant_context=tenant_context or None)


class SummaryMessage(BaseModel):
    role: str = "user"
    content: str = ""


class SummaryRequest(BaseModel):
    messages: list[SummaryMessage] | None = None
    message_ids: list[str] | None = None


@router.post("/summary", response_model=AISummaryResponse)
async def summary_route(
    data: SummaryRequest,
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    if data.messages:
        msg_list = [{"role": m.role, "content": m.content} for m in data.messages]
    elif data.message_ids:
        msg_list = [{"id": mid} for mid in data.message_ids]
    else:
        msg_list = []
    summary = await generate_summary(msg_list)
    return AISummaryResponse(summary_text=summary)


@router.post("/chat", response_model=ChatResponse)
async def chat_route(
    data: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    """Тестовый чат: отправьте историю сообщений, получите ответ ИИ. Учитывается база знаний и каталог клиники."""
    user_id, tenant_id = user_id_and_tenant
    msgs = [{"role": m.role, "content": m.content} for m in data.messages]
    tenant_context = await build_ai_context(db, UUID(tenant_id), include_catalog=True, include_kb=True, kb_limit=10)
    reply = await chat_completion(msgs, tenant_knowledge=tenant_context or None)
    return ChatResponse(reply=reply)
