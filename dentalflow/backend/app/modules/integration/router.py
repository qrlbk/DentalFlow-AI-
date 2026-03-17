import json
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_tenant_access
from app.core.webhook_verify import verify_whatsapp_signature, verify_email_inbound_auth
from app.schemas.integration import IntegrationCreate, IntegrationResponse
from app.modules.integration.service import (
    create_integration,
    handle_whatsapp_webhook,
    handle_email_inbound,
)

router = APIRouter()


class EmailInboundPayload(BaseModel):
    from_email: str
    to_email: str = ""
    subject: str = ""
    text: str = ""
    body: str = ""  # alias some providers use


@router.post("", response_model=IntegrationResponse, status_code=status.HTTP_201_CREATED)
async def create_integration_route(
    data: IntegrationCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    integration = await create_integration(db, UUID(tenant_id), data)
    return IntegrationResponse.model_validate(integration)


@router.post("/webhook/whatsapp")
async def whatsapp_webhook(request: Request):
    body_bytes = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")
    if not verify_whatsapp_signature(body_bytes, signature):
        return JSONResponse(
            content={"detail": "Invalid signature"},
            status_code=status.HTTP_403_FORBIDDEN,
        )
    try:
        body = json.loads(body_bytes.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JSONResponse(
            content={"detail": "Invalid JSON"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return await handle_whatsapp_webhook(body)


@router.post("/email/inbound")
async def email_inbound_webhook(
    request: Request,
    payload: EmailInboundPayload,
    db: AsyncSession = Depends(get_db),
):
    """
    Webhook for inbound email (e.g. SendGrid Inbound Parse, Mailgun).
    When EMAIL_INBOUND_WEBHOOK_SECRET is set, Authorization: Bearer <secret> is required.
    """
    auth_header = request.headers.get("Authorization")
    if not verify_email_inbound_auth(auth_header):
        return JSONResponse(
            content={"detail": "Unauthorized"},
            status_code=status.HTTP_403_FORBIDDEN,
        )
    text = payload.text or payload.body
    result = await handle_email_inbound(
        db,
        from_email=payload.from_email,
        to_email=payload.to_email,
        subject=payload.subject,
        text=text,
    )
    if not result.get("ok"):
        code = status.HTTP_503_SERVICE_UNAVAILABLE if "not configured" in result.get("error", "") else status.HTTP_400_BAD_REQUEST
        return JSONResponse(content=result, status_code=code)
    return result
