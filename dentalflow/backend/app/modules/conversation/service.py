import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.conversation import Conversation, Message
from app.models.enums import ConversationStatus, MessageSenderType
from app.schemas.conversation import MessageCreate, ConversationStatusUpdate
from app.core.exceptions import NotFoundError


async def create_conversation(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    client_id: uuid.UUID,
    channel: str,
) -> Conversation:
    conv = Conversation(
        tenant_id=tenant_id,
        client_id=client_id,
        channel=channel,
        status=ConversationStatus.NEW,
        ai_mode=True,
    )
    db.add(conv)
    await db.flush()
    return conv


async def get_conversation_by_client_channel(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    client_id: uuid.UUID,
    channel: str,
) -> Conversation | None:
    r = await db.execute(
        select(Conversation)
        .where(
            Conversation.tenant_id == tenant_id,
            Conversation.client_id == client_id,
            Conversation.channel == channel,
        )
        .options(selectinload(Conversation.messages))
        .order_by(Conversation.created_at.desc())
        .limit(1)
    )
    return r.scalar_one_or_none()


async def list_conversations(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    status: str | None = None,
    channel: str | None = None,
    assigned_user_id: uuid.UUID | None = None,
    client_id: uuid.UUID | None = None,
    page: int = 1,
    size: int = 20,
):
    q = select(Conversation).where(Conversation.tenant_id == tenant_id)
    if status:
        q = q.where(Conversation.status == ConversationStatus(status))
    if channel:
        q = q.where(Conversation.channel == channel)
    if assigned_user_id is not None:
        q = q.where(Conversation.assigned_user_id == assigned_user_id)
    if client_id is not None:
        q = q.where(Conversation.client_id == client_id)
    q = q.order_by(Conversation.last_message_at.desc().nullslast()).offset((page - 1) * size).limit(size)
    r = await db.execute(q)
    return list(r.scalars().all())


async def get_conversation(
    db: AsyncSession, conversation_id: uuid.UUID, tenant_id: uuid.UUID
) -> Conversation | None:
    r = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id, Conversation.tenant_id == tenant_id)
        .options(selectinload(Conversation.messages))
    )
    return r.scalar_one_or_none()


async def create_message(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    conversation_id: uuid.UUID,
    data: MessageCreate,
    sender_type: MessageSenderType,
    sender_id: uuid.UUID | None = None,
) -> Message:
    msg = Message(
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        sender_type=sender_type,
        sender_id=sender_id,
        text=data.text,
    )
    db.add(msg)
    await db.flush()
    conv = await get_conversation(db, conversation_id, tenant_id)
    if conv:
        conv.last_message_at = datetime.utcnow()
        await db.flush()
    return msg


async def update_conversation_status(
    db: AsyncSession,
    conversation_id: uuid.UUID,
    tenant_id: uuid.UUID,
    data: ConversationStatusUpdate,
) -> Conversation | None:
    conv = await get_conversation(db, conversation_id, tenant_id)
    if not conv:
        return None
    conv.status = ConversationStatus(data.status)
    if data.assigned_user_id is not None:
        conv.assigned_user_id = data.assigned_user_id
    await db.flush()
    return conv
