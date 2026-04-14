import json
import time
from dataclasses import asdict
from secrets import compare_digest
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.metrics import (
    external_api_fail_total,
    integration_decrypt_fail_total,
    integration_inbound_total,
    integration_webhook_auth_fail_total,
)
from app.core.database import get_db
from app.core.deps import require_tenant_access
from app.core.webhook_verify import verify_whatsapp_signature, verify_email_inbound_auth
from app.schemas.integration import IntegrationCreate, IntegrationResponse
from app.modules.integration.service import (
    create_integration,
    disable_telegram_webhook,
    ensure_telegram_webhook,
    get_integration_by_provider,
    list_integrations,
    test_integration,
    to_response_payload,
    upsert_integration,
)
from app.modules.integration.job_service import create_integration_job
from app.models.integration import Integration
from app.models.integration_raw_event import IntegrationRawEvent
from app.modules.integration.whatsapp import WAInboundMessage, parse_webhook_payload
from app.modules.integration.telegram import parse_telegram_update
from app.workers.integration_inbound import (
    process_email_inbound_job,
    process_telegram_inbound_job,
    process_whatsapp_inbound_message_job,
    process_whatsapp_status_updates_job,
)

router = APIRouter()


@router.get("/whatsapp-web/bridge-config")
async def whatsapp_web_bridge_config_route(
    request: Request,
    tenant_id: UUID = Query(..., description="Tenant that owns the WhatsApp Cloud integration"),
    db: AsyncSession = Depends(get_db),
):
    """
    Bootstrap for whatsapp-web-bridge: returns inbound/bridge secrets and phone_number_id
    from settings + first active WhatsApp integration (config.phone_number_id).
    """
    got = (request.headers.get("X-WhatsApp-Web-Setup") or "").strip()
    expected = (settings.whatsapp_web_bridge_setup_token or "").strip()
    if not expected or not got or not compare_digest(got, expected):
        integration_webhook_auth_fail_total.labels(provider="whatsapp_web").inc()
        return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": "Forbidden"})

    inbound = (settings.whatsapp_web_inbound_secret or "").strip()
    bridge = (settings.whatsapp_web_bridge_secret or "").strip()
    if not inbound or not bridge:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "WhatsApp Web inbound/bridge secrets not set in backend settings"},
        )

    phone_number_id = ""
    r = await db.execute(
        select(Integration)
        .where(
            Integration.tenant_id == tenant_id,
            Integration.provider == "whatsapp",
            Integration.status == "active",
        )
        .order_by(Integration.updated_at.desc())
    )
    for integ in r.scalars().all():
        cfg = integ.config or {}
        p = (cfg.get("phone_number_id") or "").strip()
        if p:
            phone_number_id = p
            break

    if not phone_number_id:
        phone_number_id = (settings.whatsapp_web_phone_number_id or "").strip()
    if not phone_number_id:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "detail": (
                    "phone_number_id missing: enable WhatsApp integration with phone_number_id "
                    "or set WHATSAPP_WEB_PHONE_NUMBER_ID"
                )
            },
        )

    return {
        "inbound_secret": inbound,
        "bridge_secret": bridge,
        "phone_number_id": phone_number_id,
    }


class WhatsAppWebInboundPayload(BaseModel):
    """Inbound from unofficial WhatsApp Web bridge (Baileys). For testing only."""

    wa_message_id: str
    from_phone: str
    text: str
    phone_number_id: str | None = None
    sender_name: str | None = None


async def _is_duplicate_raw_event(
    db: AsyncSession,
    *,
    provider: str,
    tenant_id: UUID | None,
    external_event_id: str | None,
) -> bool:
    if not external_event_id:
        return False
    r = await db.execute(
        select(IntegrationRawEvent.id).where(
            IntegrationRawEvent.provider == provider,
            IntegrationRawEvent.tenant_id == tenant_id,
            IntegrationRawEvent.external_event_id == external_event_id,
        ).limit(1)
    )
    return r.scalar_one_or_none() is not None


async def _save_raw_event(
    db: AsyncSession,
    *,
    provider: str,
    tenant_id: UUID | None,
    external_event_id: str | None,
    payload: dict,
    headers_subset: dict | None,
) -> None:
    db.add(
        IntegrationRawEvent(
            tenant_id=tenant_id,
            provider=provider,
            external_event_id=external_event_id,
            payload=payload,
            headers_subset=headers_subset,
            processing_state="pending",
        )
    )
    await db.flush()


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
    return IntegrationResponse.model_validate(to_response_payload(integration))


@router.get("", response_model=list[IntegrationResponse])
async def list_integrations_route(
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    rows = await list_integrations(db, UUID(tenant_id))
    return [IntegrationResponse.model_validate(to_response_payload(r)) for r in rows]


@router.get("/{provider}", response_model=IntegrationResponse)
async def get_integration_route(
    provider: str,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    row = await get_integration_by_provider(db, UUID(tenant_id), provider)
    if not row:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": "Not found"})
    return IntegrationResponse.model_validate(to_response_payload(row))


@router.put("/{provider}", response_model=IntegrationResponse)
async def upsert_integration_route(
    provider: str,
    data: IntegrationCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    row = await upsert_integration(db, UUID(tenant_id), provider, data.config)
    return IntegrationResponse.model_validate(to_response_payload(row))


@router.post("/{provider}/test")
async def test_integration_route(
    provider: str,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    row = await get_integration_by_provider(db, UUID(tenant_id), provider)
    if not row:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": "Not found"})
    ok, error = await test_integration(db, row)
    from datetime import datetime

    row.last_checked_at = datetime.utcnow()
    row.last_error = error
    row.status = "active" if ok else "error"
    await db.flush()
    return {"ok": ok, "error": error, "status": row.status}


@router.post("/{provider}/enable", response_model=IntegrationResponse)
async def enable_integration_route(
    provider: str,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    row = await get_integration_by_provider(db, UUID(tenant_id), provider)
    if not row:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": "Not found"})
    if provider == "telegram":
        ok, error = await ensure_telegram_webhook(row)
        if not ok:
            row.status = "error"
            row.last_error = error
            row.webhook_status = "error"
            await db.flush()
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"detail": error or "failed to set telegram webhook"},
            )
        from datetime import datetime

        row.webhook_status = "verified"
        row.webhook_verified_at = datetime.utcnow()
        row.last_error = None
    row.status = "active"
    await db.flush()
    return IntegrationResponse.model_validate(to_response_payload(row))


@router.post("/{provider}/disable", response_model=IntegrationResponse)
async def disable_integration_route(
    provider: str,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    row = await get_integration_by_provider(db, UUID(tenant_id), provider)
    if not row:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": "Not found"})
    if provider == "telegram":
        ok, error = await disable_telegram_webhook(row)
        if not ok:
            row.last_error = error
            row.webhook_status = "error"
        else:
            row.webhook_status = "disabled"
    row.status = "disabled"
    await db.flush()
    return IntegrationResponse.model_validate(to_response_payload(row))


@router.post("/whatsapp-web/inbound")
async def whatsapp_web_inbound_route(
    request: Request,
    body: WhatsAppWebInboundPayload,
    db: AsyncSession = Depends(get_db),
):
    """
    Receive messages from the local WhatsApp Web (Baileys) bridge.
    Uses the same Celery path as Meta Cloud API inbound (`wa_inbound_message`).
    """
    got = (request.headers.get("X-WhatsApp-Web-Secret") or "").strip()
    expected = (settings.whatsapp_web_inbound_secret or "").strip()
    if not expected or not got or not compare_digest(got, expected):
        integration_webhook_auth_fail_total.labels(provider="whatsapp_web").inc()
        return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": "Forbidden"})

    pid = (body.phone_number_id or "").strip() or (settings.whatsapp_web_phone_number_id or "").strip()
    if not pid:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": "phone_number_id required (request body or WHATSAPP_WEB_PHONE_NUMBER_ID)"},
        )

    wa_msg = WAInboundMessage(
        wa_message_id=(body.wa_message_id or "").strip() or f"web-{int(time.time() * 1000)}",
        from_phone=(body.from_phone or "").lstrip("+").strip(),
        sender_name=body.sender_name,
        timestamp=str(int(time.time())),
        message_type="text",
        text_body=(body.text or "").strip() or None,
        phone_number_id=pid,
    )

    duplicate = await _is_duplicate_raw_event(
        db,
        provider="whatsapp_web",
        tenant_id=None,
        external_event_id=wa_msg.wa_message_id,
    )
    if duplicate:
        return {"ok": True, "duplicate": True}

    await _save_raw_event(
        db,
        provider="whatsapp_web",
        tenant_id=None,
        external_event_id=wa_msg.wa_message_id,
        payload=body.model_dump(),
        headers_subset={"from_phone": wa_msg.from_phone},
    )
    job = await create_integration_job(
        db,
        tenant_id=None,
        provider="whatsapp",
        job_type="wa_inbound_message",
        queue_name="inbound_processing",
        external_event_id=wa_msg.wa_message_id,
        correlation_id=getattr(request.state, "request_id", None),
        payload_sanitized={"text_preview": (body.text or "")[:200]},
        headers_subset={"from_phone": wa_msg.from_phone},
    )
    process_whatsapp_inbound_message_job.apply_async(
        args=[str(job.id), asdict(wa_msg)],
        queue="inbound_processing",
    )
    integration_inbound_total.labels(provider="whatsapp_web", tenant_id="", status="enqueued").inc()
    await db.commit()
    return JSONResponse(content={"ok": True, "enqueued_job_id": str(job.id)}, status_code=status.HTTP_202_ACCEPTED)


@router.post("/whatsapp-web/transcribe")
async def whatsapp_web_transcribe_route(
    request: Request,
    audio: UploadFile = File(...),
    language: str | None = Form(None),
):
    """
    STT for WhatsApp Web bridge: multipart audio, same auth as /whatsapp-web/inbound.
    """
    got = (request.headers.get("X-WhatsApp-Web-Secret") or "").strip()
    expected = (settings.whatsapp_web_inbound_secret or "").strip()
    if not expected or not got or not compare_digest(got, expected):
        integration_webhook_auth_fail_total.labels(provider="whatsapp_web").inc()
        return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": "Forbidden"})

    raw = await audio.read()
    if len(raw) > int(settings.transcription_max_bytes):
        return JSONResponse(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            content={"detail": "Audio file too large"},
        )
    filename = (audio.filename or "voice.ogg").strip() or "voice.ogg"
    try:
        from app.modules.transcription.service import transcribe_audio

        text = await transcribe_audio(raw, filename, audio.content_type, language)
    except ValueError as e:
        msg = str(e)
        if "openai_api_key" in msg:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"detail": "Transcription is not configured"},
            )
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"detail": msg})
    return {"text": text or ""}


@router.get("/webhook/whatsapp")
async def whatsapp_webhook_verify(
    request: Request,
):
    """Meta webhook URL verification (hub.challenge handshake)."""
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")
    # Dev convenience:
    # If WHATSAPP_VERIFY_TOKEN is not configured, allow any verify_token to pass
    # so the webhook can be verified quickly during local/LAN testing.
    if mode == "subscribe" and challenge:
        vt = (settings.whatsapp_verify_token or "").strip()
        if not vt:
            return JSONResponse(
                content={"detail": "WHATSAPP_VERIFY_TOKEN is not configured"},
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if (
            token
            and len(token) == len(vt)
            and compare_digest(token, vt)
        ):
            return PlainTextResponse(content=challenge or "")
    return JSONResponse(content={"detail": "Forbidden"}, status_code=status.HTTP_403_FORBIDDEN)


@router.post("/webhook/whatsapp")
async def whatsapp_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    body_bytes = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")
    if not verify_whatsapp_signature(body_bytes, signature):
        integration_webhook_auth_fail_total.labels(provider="whatsapp").inc()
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
    messages, statuses = parse_webhook_payload(body)

    correlation_id = getattr(request.state, "request_id", None)

    # Thin webhook: only parse -> create jobs -> enqueue. Heavy work happens in Celery workers.
    if len(messages) > settings.integration_webhook_max_jobs_per_request:
        return JSONResponse(
            content={
                "detail": "Webhook too large",
                "enqueued_jobs_limit": settings.integration_webhook_max_jobs_per_request,
            },
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    truncated_statuses = False
    if len(statuses) > settings.integration_webhook_max_status_updates_per_request:
        statuses = statuses[: settings.integration_webhook_max_status_updates_per_request]
        truncated_statuses = True

    for msg in messages:
        duplicate = await _is_duplicate_raw_event(
            db,
            provider="whatsapp",
            tenant_id=None,
            external_event_id=msg.wa_message_id,
        )
        if duplicate:
            continue
        await _save_raw_event(
            db,
            provider="whatsapp",
            tenant_id=None,
            external_event_id=msg.wa_message_id,
            payload=msg.__dict__,
            headers_subset={"phone_number_id": msg.phone_number_id},
        )
        text_preview = (msg.text_body or "")[:200] if msg.text_body else None
        job = await create_integration_job(
            db,
            tenant_id=None,
            provider="whatsapp",
            job_type="wa_inbound_message",
            queue_name="inbound_processing",
            external_event_id=msg.wa_message_id,
            correlation_id=correlation_id,
            payload_sanitized={"message_type": msg.message_type, "text_preview": text_preview},
            headers_subset={"phone_number_id": msg.phone_number_id},
        )
        integration_inbound_total.labels(
            provider="whatsapp", tenant_id=str(job.tenant_id or ""), status="enqueued"
        ).inc()
        process_whatsapp_inbound_message_job.apply_async(
            args=[str(job.id), msg.__dict__],
            queue="inbound_processing",
        )

    if statuses:
        process_whatsapp_status_updates_job.apply_async(
            args=[[st.__dict__ for st in statuses]],
            queue="inbound_processing",
        )

    return JSONResponse(
        content={
            "received": True,
            "enqueued_messages": len(messages),
            "enqueued_status_batches": 1 if statuses else 0,
            "truncated_statuses": truncated_statuses,
        },
        status_code=status.HTTP_200_OK,
    )


@router.post("/webhook/telegram/{public_webhook_id}")
async def telegram_webhook(
    public_webhook_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    body = await request.json()
    integration = (
        await db.execute(
            select(Integration).where(
                Integration.provider == "telegram",
                Integration.status == "active",
                Integration.config["public_webhook_id"].astext == public_webhook_id,
            ).limit(1)
        )
    ).scalar_one_or_none()
    if not integration:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": "Not found"})

    from app.core.crypto import decrypt_secret

    cfg = integration.config or {}
    try:
        expected_secret = decrypt_secret(cfg.get("secret_token_encrypted") or "")
    except Exception:
        integration_decrypt_fail_total.labels(provider="telegram").inc()
        integration_webhook_auth_fail_total.labels(provider="telegram").inc()
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": "Webhook secret unavailable; cannot verify request"},
        )
    header_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token") or ""
    if not expected_secret or header_secret != expected_secret:
        integration_webhook_auth_fail_total.labels(provider="telegram").inc()
        return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": "Invalid secret token"})

    inbound = parse_telegram_update(body)
    if not inbound:
        return {"ok": True, "ignored": True}

    duplicate = await _is_duplicate_raw_event(
        db,
        provider="telegram",
        tenant_id=integration.tenant_id,
        external_event_id=inbound.external_event_id,
    )
    if duplicate:
        return {"ok": True, "duplicate": True}

    await _save_raw_event(
        db,
        provider="telegram",
        tenant_id=integration.tenant_id,
        external_event_id=inbound.external_event_id,
        payload=body,
        headers_subset={"telegram_update_id": inbound.external_event_id},
    )
    job = await create_integration_job(
        db,
        tenant_id=integration.tenant_id,
        provider="telegram",
        job_type="telegram_inbound",
        queue_name="inbound_processing",
        external_event_id=inbound.external_event_id,
        correlation_id=getattr(request.state, "request_id", None),
        payload_sanitized={"text_preview": (inbound.text or "[voice]")[:200]},
        headers_subset={"from_user_id": inbound.from_user_id},
    )
    process_telegram_inbound_job.apply_async(
        args=[str(job.id), str(integration.tenant_id), inbound.__dict__],
        queue="inbound_processing",
    )
    integration_inbound_total.labels(
        provider="telegram", tenant_id=str(integration.tenant_id), status="enqueued"
    ).inc()
    return JSONResponse(content={"ok": True, "enqueued_job_id": str(job.id)}, status_code=status.HTTP_202_ACCEPTED)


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
    tenant_id_str = (settings.email_inbound_tenant_id or "").strip()
    if not tenant_id_str:
        return JSONResponse(
            content={"detail": "email inbound not configured"},
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    text = payload.text or payload.body
    correlation_id = getattr(request.state, "request_id", None)

    job = await create_integration_job(
        db,
        tenant_id=None,
        provider="email",
        job_type="email_inbound",
        queue_name="inbound_processing",
        external_event_id=None,
        correlation_id=correlation_id,
        payload_sanitized={
            "from_email": (payload.from_email or "").strip()[:120],
            "subject": (payload.subject or "").strip()[:160],
        },
        headers_subset={"to_email": (payload.to_email or "").strip()[:120]},
    )

    process_email_inbound_job.apply_async(
        args=[
            str(job.id),
            {
                "from_email": payload.from_email,
                "to_email": payload.to_email,
                "subject": payload.subject,
                "text": text,
            },
        ],
        queue="inbound_processing",
    )

    return JSONResponse(
        content={"ok": True, "enqueued_job_id": str(job.id)},
        status_code=status.HTTP_202_ACCEPTED,
    )
