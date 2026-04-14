from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_tenant_access
from app.core.audit import log as audit_log, get_client_ip
from app.core.pubsub import publish, widget_client_channel, inbox_channel
from app.modules.analytics.service import emit_event
from app.schemas.conversation import ConversationResponse, MessageCreate, MessageResponse, ConversationStatusUpdate
from app.modules.conversation.service import (
    list_conversations,
    get_conversation,
    create_message,
    update_conversation_status,
)
from app.core.exceptions import NotFoundError
from app.models.enums import ConversationStatus, MessageSenderType
from app.models.ai_models import AIRun

router = APIRouter()


@router.get("", response_model=list[ConversationResponse])
async def list_conversations_route(
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    status: str | None = Query(None),
    channel: str | None = Query(None),
    client_id: UUID | None = Query(None),
    branch_id: UUID | None = Query(None),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    _user_id, tenant_id = user_id_and_tenant
    if status is not None:
        try:
            ConversationStatus(status)
        except ValueError:
            from fastapi import HTTPException
            raise HTTPException(422, detail=f"Invalid status: {status}")
    items = await list_conversations(
        db, UUID(tenant_id), status=status, channel=channel, client_id=client_id, branch_id=branch_id, search=search, page=page, size=size
    )
    return [ConversationResponse.model_validate(c) for c in items]


@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation_route(
    conversation_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    conv = await get_conversation(db, conversation_id, tenant_id)
    if not conv:
        raise NotFoundError("Conversation not found")
    return ConversationResponse.model_validate(conv)


@router.get("/{conversation_id}/messages", response_model=list[MessageResponse])
async def list_messages_route(
    conversation_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    conv = await get_conversation(db, conversation_id, tenant_id)
    if not conv:
        raise NotFoundError("Conversation not found")
    return [MessageResponse.model_validate(m) for m in conv.messages]


@router.post("/{conversation_id}/reply", response_model=MessageResponse)
async def reply_to_conversation(
    conversation_id: UUID,
    data: MessageCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    user_id, tenant_id = user_id_and_tenant
    conv = await get_conversation(db, conversation_id, UUID(tenant_id))
    if not conv:
        raise NotFoundError("Conversation not found")
    msg = await create_message(
        db,
        UUID(tenant_id),
        conversation_id,
        data,
        sender_type=MessageSenderType.HUMAN,
        sender_id=UUID(user_id),
    )
    publish(
        widget_client_channel(str(conv.client_id)),
        {
            "type": "human_reply",
            "message_id": str(msg.id),
            "text": msg.text,
            "conversation_id": str(conversation_id),
        },
    )
    publish(
        inbox_channel(str(tenant_id)),
        {
            "type": "new_message",
            "conversation_id": str(conversation_id),
            "client_id": str(conv.client_id),
        },
    )
    await emit_event(db, UUID(tenant_id), "human_reply_sent", "conversation", conversation_id, None)
    return MessageResponse.model_validate(msg)


@router.patch("/{conversation_id}", response_model=ConversationResponse)
async def update_conversation_route(
    conversation_id: UUID,
    data: ConversationStatusUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    user_id, tenant_id = user_id_and_tenant
    existing = await get_conversation(db, conversation_id, tenant_id)
    conv = await update_conversation_status(db, conversation_id, tenant_id, data)
    if not conv:
        raise NotFoundError("Conversation not found")
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id),
        action="conversation.update",
        entity_type="conversation",
        entity_id=conv.id,
        old_value=ConversationResponse.model_validate(existing).model_dump(mode="json") if existing else None,
        new_value=ConversationResponse.model_validate(conv).model_dump(mode="json"),
        ip_address=get_client_ip(request),
    )
    return ConversationResponse.model_validate(conv)


@router.get("/{conversation_id}/ai-context")
async def get_conversation_ai_context(
    conversation_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    """Return the latest AI classification run for this conversation."""
    _user_id, tenant_id = user_id_and_tenant
    conv = await get_conversation(db, conversation_id, tenant_id)
    if not conv:
        raise NotFoundError("Conversation not found")
    r = await db.execute(
        select(AIRun)
        .where(
            AIRun.conversation_id == conversation_id,
            AIRun.tenant_id == UUID(str(tenant_id)),
            AIRun.task_type == "classify",
        )
        .order_by(AIRun.created_at.desc())
        .limit(1)
    )
    ai_run = r.scalar_one_or_none()
    if not ai_run or not ai_run.output_payload:
        return {
            "intent": None,
            "confidence": None,
            "suggested_response": None,
            "escalation_required": None,
            "escalation_reason": None,
            "extracted_entities": None,
        }
    out = ai_run.output_payload
    return {
        "intent": out.get("intent"),
        "confidence": out.get("confidence"),
        "suggested_response": out.get("suggested_response"),
        "escalation_required": out.get("escalation_required"),
        "escalation_reason": out.get("escalation_reason"),
        "extracted_entities": out.get("extracted_entities"),
    }
