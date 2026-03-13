import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.pubsub import publish, inbox_channel
from app.models.integration import Integration
from app.schemas.integration import IntegrationCreate
from app.schemas.client import ClientCreate
from app.schemas.conversation import MessageCreate
from app.modules.client.service import create_client, get_client_by_email
from app.modules.conversation.service import (
    create_conversation,
    create_message,
    get_conversation_by_client_channel,
)
from app.models.enums import MessageSenderType


EMAIL_CHANNEL = "email"


async def create_integration(
    db: AsyncSession, tenant_id: uuid.UUID, data: IntegrationCreate
) -> Integration:
    integration = Integration(
        tenant_id=tenant_id,
        provider=data.provider,
        config=data.config,
        status="pending",
    )
    db.add(integration)
    await db.flush()
    return integration


async def handle_whatsapp_webhook(payload: dict) -> dict:
    # Stub: validate signature, parse message, create conversation/message
    return {"received": True}


async def handle_email_inbound(
    db: AsyncSession,
    from_email: str,
    to_email: str,
    subject: str,
    text: str,
) -> dict:
    """
    Process inbound email: resolve tenant, find or create client, create conversation/message, notify inbox.
    Requires settings.email_inbound_tenant_id to be set (UUID string).
    """
    tenant_id_str = (settings.email_inbound_tenant_id or "").strip()
    if not tenant_id_str:
        return {"ok": False, "error": "email_inbound_tenant_id not configured"}
    try:
        tenant_id = uuid.UUID(tenant_id_str)
    except ValueError:
        return {"ok": False, "error": "invalid email_inbound_tenant_id"}
    from_email = (from_email or "").strip()
    if not from_email:
        return {"ok": False, "error": "missing from_email"}
    client = await get_client_by_email(db, tenant_id, from_email)
    if not client:
        client = await create_client(
            db,
            tenant_id,
            ClientCreate(email=from_email, source_channel=EMAIL_CHANNEL),
        )
    conv = await get_conversation_by_client_channel(db, tenant_id, client.id, EMAIL_CHANNEL)
    if not conv:
        conv = await create_conversation(db, tenant_id, client.id, EMAIL_CHANNEL)
    body = f"Тема: {subject}\n\n{text}" if subject else text
    msg = await create_message(
        db,
        tenant_id,
        conv.id,
        MessageCreate(text=body),
        sender_type=MessageSenderType.CLIENT,
        sender_id=client.id,
    )
    publish(
        inbox_channel(str(tenant_id)),
        {"type": "new_message", "conversation_id": str(conv.id), "client_id": str(client.id)},
    )
    return {"ok": True, "conversation_id": str(conv.id), "message_id": str(msg.id)}
