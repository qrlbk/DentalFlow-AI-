import logging
import uuid
from datetime import datetime
import secrets
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import apply_rls_tenant
from app.core.crypto import decrypt_secret, encrypt_secret, mask_secret
from app.core.pubsub import publish, inbox_channel
from app.models.integration import Integration
from app.models.conversation import Message
from app.schemas.integration import (
    IntegrationCreate,
    IntegrationStatusEnum,
    TelegramIntegrationConfig,
    WhatsAppIntegrationConfig,
)
from app.schemas.client import ClientCreate
from app.schemas.conversation import MessageCreate
from app.modules.client.service import create_client, get_client_by_email, get_client_by_phone
from app.modules.conversation.service import (
    create_conversation,
    create_message,
    get_conversation_by_client_channel,
)
from app.modules.analytics.service import emit_event
from app.models.enums import MessageSenderType
from app.modules.integration.whatsapp import (
    download_whatsapp_cloud_media,
    parse_webhook_payload,
    WAInboundMessage,
    WAStatusUpdate,
)
from app.modules.integration.telegram import (
    TelegramInboundMessage,
    download_telegram_file_bytes,
)
from app.core.ai_mutation_policy import normalize_ai_mutations_policy

logger = logging.getLogger(__name__)

EMAIL_CHANNEL = "email"
WHATSAPP_CHANNEL = "whatsapp"
TELEGRAM_CHANNEL = "telegram"
TELEGRAM_AI_MODES = {"agent_booking", "classifier_memory"}


def _build_telegram_webhook_url(public_webhook_id: str) -> str:
    base = (settings.backend_public_url or "").strip().rstrip("/")
    return f"{base}/api/v1/integrations/webhook/telegram/{public_webhook_id}"


def _is_public_https_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    if host in {"localhost", "127.0.0.1"}:
        return False
    return bool(host)


async def create_integration(
    db: AsyncSession, tenant_id: uuid.UUID, data: IntegrationCreate
) -> Integration:
    cfg = _encrypt_provider_config(data.provider, data.config, None)
    integration = Integration(
        tenant_id=tenant_id,
        provider=data.provider,
        config=cfg,
        status=IntegrationStatusEnum.PENDING.value,
        encryption_version="v1",
        key_id=settings.integration_crypto_key_id,
    )
    db.add(integration)
    await db.flush()
    return integration


def _encrypt_provider_config(provider: str, config: dict, existing_config: dict | None = None) -> dict:
    provider = provider.lower().strip()
    if provider == "whatsapp":
        existing_cfg = dict(existing_config or {})
        phone_number_id = (config.get("phone_number_id") or existing_cfg.get("phone_number_id") or "").strip()
        access_token = (config.get("access_token") or "").strip()
        if not access_token and existing_cfg.get("access_token_encrypted"):
            try:
                access_token = decrypt_secret(existing_cfg.get("access_token_encrypted"))
            except Exception:
                access_token = ""
        wa = WhatsAppIntegrationConfig.model_validate(
            {
                "phone_number_id": phone_number_id,
                "access_token": access_token,
                "waba_id": config.get("waba_id", existing_cfg.get("waba_id")),
                "business_id": config.get("business_id", existing_cfg.get("business_id")),
            }
        )
        ai_mode = str(config.get("ai_mode") or existing_cfg.get("ai_mode") or "agent_booking").strip().lower()
        if ai_mode not in TELEGRAM_AI_MODES:
            ai_mode = "agent_booking"
        memory_turns_raw = config.get("memory_turns", existing_cfg.get("memory_turns", 24))
        try:
            memory_turns = int(memory_turns_raw)
        except (TypeError, ValueError):
            memory_turns = 24
        memory_turns = max(6, min(memory_turns, 60))
        booking_confirm_mode = str(
            config.get("booking_confirm_mode")
            or existing_cfg.get("booking_confirm_mode")
            or "always_confirm"
        ).strip().lower()
        if booking_confirm_mode != "always_confirm":
            booking_confirm_mode = "always_confirm"
        ai_mut = normalize_ai_mutations_policy(
            str(
                config.get("ai_appointments_mutations")
                or existing_cfg.get("ai_appointments_mutations")
                or "off"
            )
        )
        return {
            "phone_number_id": wa.phone_number_id,
            "access_token_encrypted": encrypt_secret(wa.access_token),
            "waba_id": wa.waba_id,
            "business_id": wa.business_id,
            "ai_mode": ai_mode,
            "memory_turns": memory_turns,
            "booking_confirm_mode": booking_confirm_mode,
            "ai_appointments_mutations": ai_mut,
            "encryption_version": "v1",
            "key_id": settings.integration_crypto_key_id,
        }
    if provider == "telegram":
        existing_cfg = dict(existing_config or {})
        bot_token = (config.get("bot_token") or "").strip()
        if not bot_token and existing_cfg.get("bot_token_encrypted"):
            try:
                bot_token = decrypt_secret(existing_cfg.get("bot_token_encrypted"))
            except Exception:
                bot_token = ""
        ai_mode = str(config.get("ai_mode") or existing_cfg.get("ai_mode") or "agent_booking").strip().lower()
        if ai_mode not in TELEGRAM_AI_MODES:
            ai_mode = "agent_booking"
        memory_turns_raw = config.get("memory_turns", existing_cfg.get("memory_turns", 24))
        try:
            memory_turns = int(memory_turns_raw)
        except (TypeError, ValueError):
            memory_turns = 24
        memory_turns = max(6, min(memory_turns, 60))
        booking_confirm_mode = str(
            config.get("booking_confirm_mode")
            or existing_cfg.get("booking_confirm_mode")
            or "always_confirm"
        ).strip().lower()
        if booking_confirm_mode != "always_confirm":
            booking_confirm_mode = "always_confirm"
        ai_mut = normalize_ai_mutations_policy(
            str(
                config.get("ai_appointments_mutations")
                or existing_cfg.get("ai_appointments_mutations")
                or "off"
            )
        )
        tg = TelegramIntegrationConfig.model_validate(
            {
                "bot_token": bot_token,
                "bot_username": config.get("bot_username", existing_cfg.get("bot_username")),
            }
        )
        return {
            "bot_token_encrypted": encrypt_secret(tg.bot_token),
            "bot_username": tg.bot_username,
            "ai_mode": ai_mode,
            "memory_turns": memory_turns,
            "booking_confirm_mode": booking_confirm_mode,
            "ai_appointments_mutations": ai_mut,
            "secret_token_encrypted": existing_cfg.get("secret_token_encrypted")
            or encrypt_secret(secrets.token_urlsafe(32)),
            "public_webhook_id": existing_cfg.get("public_webhook_id") or secrets.token_urlsafe(24),
            "encryption_version": "v1",
            "key_id": settings.integration_crypto_key_id,
        }
    return dict(config or {})


def _masked_provider_config(provider: str, config: dict | None) -> dict:
    cfg = dict(config or {})
    provider = provider.lower().strip()
    if provider == "whatsapp":
        token = ""
        enc = cfg.get("access_token_encrypted")
        if isinstance(enc, str):
            try:
                token = decrypt_secret(enc)
            except Exception:
                token = ""
        cfg["access_token_masked"] = mask_secret(token)
        cfg.pop("access_token_encrypted", None)
    if provider == "telegram":
        token = ""
        secret_token = ""
        enc = cfg.get("bot_token_encrypted")
        sec_enc = cfg.get("secret_token_encrypted")
        if isinstance(enc, str):
            try:
                token = decrypt_secret(enc)
            except Exception:
                token = ""
        if isinstance(sec_enc, str):
            try:
                secret_token = decrypt_secret(sec_enc)
            except Exception:
                secret_token = ""
        cfg["bot_token_masked"] = mask_secret(token)
        cfg["secret_token_masked"] = mask_secret(secret_token)
        cfg.pop("bot_token_encrypted", None)
        cfg.pop("secret_token_encrypted", None)
    return cfg


async def list_integrations(db: AsyncSession, tenant_id: uuid.UUID) -> list[Integration]:
    r = await db.execute(
        select(Integration).where(Integration.tenant_id == tenant_id).order_by(Integration.provider.asc())
    )
    return list(r.scalars().all())


async def get_integration_by_provider(
    db: AsyncSession, tenant_id: uuid.UUID, provider: str
) -> Integration | None:
    r = await db.execute(
        select(Integration).where(
            Integration.tenant_id == tenant_id,
            Integration.provider == provider,
        ).limit(1)
    )
    return r.scalar_one_or_none()


def telegram_ai_settings_from_config(config: dict | None) -> tuple[str, int, str, str]:
    cfg = dict(config or {})
    mode = str(cfg.get("ai_mode") or "agent_booking").strip().lower()
    if mode not in TELEGRAM_AI_MODES:
        mode = "agent_booking"
    try:
        memory_turns = int(cfg.get("memory_turns", 24))
    except (TypeError, ValueError):
        memory_turns = 24
    memory_turns = max(6, min(memory_turns, 60))
    confirm_mode = str(cfg.get("booking_confirm_mode") or "always_confirm").strip().lower()
    if confirm_mode != "always_confirm":
        confirm_mode = "always_confirm"
    ai_mut = normalize_ai_mutations_policy(str(cfg.get("ai_appointments_mutations") or "off"))
    return mode, memory_turns, confirm_mode, ai_mut


async def upsert_integration(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    provider: str,
    config: dict,
) -> Integration:
    existing = await get_integration_by_provider(db, tenant_id, provider)
    encrypted = _encrypt_provider_config(provider, config, existing.config if existing else None)
    if existing:
        existing.config = encrypted
        existing.status = IntegrationStatusEnum.PENDING.value
        existing.last_error = None
        existing.last_checked_at = None
        existing.encryption_version = "v1"
        existing.key_id = settings.integration_crypto_key_id
        await db.flush()
        return existing
    integration = Integration(
        tenant_id=tenant_id,
        provider=provider,
        config=encrypted,
        status=IntegrationStatusEnum.PENDING.value,
        encryption_version="v1",
        key_id=settings.integration_crypto_key_id,
    )
    db.add(integration)
    await db.flush()
    return integration


async def test_integration(
    db: AsyncSession,
    integration: Integration,
) -> tuple[bool, str | None]:
    provider = integration.provider.lower().strip()
    try:
        import httpx

        if provider == "whatsapp":
            cfg = integration.config or {}
            phone_number_id = cfg.get("phone_number_id")
            token_enc = cfg.get("access_token_encrypted")
            if not phone_number_id or not token_enc:
                return False, "missing_whatsapp_credentials"
            token = decrypt_secret(token_enc)
            url = f"https://graph.facebook.com/v18.0/{phone_number_id}"
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, headers={"Authorization": f"Bearer {token}"})
            if resp.status_code >= 400:
                return False, f"whatsapp_test_failed_{resp.status_code}"
            return True, None

        if provider == "telegram":
            cfg = integration.config or {}
            bot_enc = cfg.get("bot_token_encrypted")
            if not bot_enc:
                return False, "missing_telegram_credentials"
            bot_token = decrypt_secret(bot_enc)
            async with httpx.AsyncClient(timeout=15.0) as client:
                me_resp = await client.get(f"https://api.telegram.org/bot{bot_token}/getMe")
            if me_resp.status_code >= 400:
                return False, f"telegram_test_failed_{me_resp.status_code}"
            return True, None
    except Exception as exc:
        return False, str(exc)
    return True, None


async def ensure_telegram_webhook(integration: Integration) -> tuple[bool, str | None]:
    cfg = integration.config or {}
    bot_enc = cfg.get("bot_token_encrypted")
    public_webhook_id = cfg.get("public_webhook_id")
    secret_enc = cfg.get("secret_token_encrypted")
    if not bot_enc or not public_webhook_id or not secret_enc:
        return False, "missing_telegram_webhook_fields"

    webhook_url = _build_telegram_webhook_url(str(public_webhook_id))
    if not _is_public_https_url(webhook_url):
        return False, "backend_public_url_must_be_https_and_public"

    bot_token = decrypt_secret(str(bot_enc))
    secret = decrypt_secret(str(secret_enc))
    set_webhook_url = f"https://api.telegram.org/bot{bot_token}/setWebhook"
    payload = {
        "url": webhook_url,
        "secret_token": secret,
        "allowed_updates": ["message", "edited_message"],
        "drop_pending_updates": False,
    }
    try:
        import httpx

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(set_webhook_url, json=payload)
        if resp.status_code >= 400:
            return False, f"telegram_set_webhook_failed_{resp.status_code}"
        body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        if isinstance(body, dict) and body.get("ok") is False:
            desc = str(body.get("description") or "telegram_set_webhook_rejected")
            return False, desc
        return True, None
    except Exception as exc:
        return False, f"telegram_set_webhook_error:{exc}"


async def disable_telegram_webhook(integration: Integration) -> tuple[bool, str | None]:
    cfg = integration.config or {}
    bot_enc = cfg.get("bot_token_encrypted")
    if not bot_enc:
        return False, "missing_telegram_credentials"
    bot_token = decrypt_secret(str(bot_enc))
    try:
        import httpx

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"https://api.telegram.org/bot{bot_token}/deleteWebhook",
                json={"drop_pending_updates": False},
            )
        if resp.status_code >= 400:
            return False, f"telegram_delete_webhook_failed_{resp.status_code}"
        return True, None
    except Exception as exc:
        return False, f"telegram_delete_webhook_error:{exc}"


def to_response_payload(integration: Integration) -> dict:
    return {
        "id": integration.id,
        "tenant_id": integration.tenant_id,
        "provider": integration.provider,
        "status": integration.status,
        "last_sync_at": integration.last_sync_at,
        "last_error": integration.last_error,
        "last_checked_at": integration.last_checked_at,
        "last_inbound_at": integration.last_inbound_at,
        "last_outbound_at": integration.last_outbound_at,
        "webhook_status": integration.webhook_status,
        "webhook_verified_at": integration.webhook_verified_at,
        "config": _masked_provider_config(integration.provider, integration.config),
        "created_at": integration.created_at,
    }


async def _resolve_tenant_by_phone_number_id(
    db: AsyncSession, phone_number_id: str
) -> uuid.UUID | None:
    """Look up tenant_id from integrations table where provider='whatsapp' and config contains the phone_number_id."""
    if not phone_number_id:
        return None
    r = await db.execute(
        select(Integration.tenant_id).where(
            Integration.provider == "whatsapp",
        )
    )
    for (tid,) in r.all():
        integration = await db.execute(
            select(Integration).where(
                Integration.tenant_id == tid,
                Integration.provider == "whatsapp",
            )
        )
        integ = integration.scalar_one_or_none()
        if integ and integ.config and integ.config.get("phone_number_id") == phone_number_id:
            return tid

    if settings.whatsapp_phone_number_id == phone_number_id:
        tenant_id_str = (settings.email_inbound_tenant_id or "").strip()
        if tenant_id_str:
            try:
                return uuid.UUID(tenant_id_str)
            except ValueError:
                pass
    return None


async def _whatsapp_access_token_for_phone_number_id(
    db: AsyncSession, phone_number_id: str
) -> str | None:
    """Bearer token for WhatsApp Cloud media download (matches routing phone_number_id)."""
    pid = (phone_number_id or "").strip()
    if not pid:
        return None
    r = await db.execute(select(Integration).where(Integration.provider == "whatsapp"))
    for row in r.scalars().all():
        cfg = row.config or {}
        if (cfg.get("phone_number_id") or "").strip() != pid:
            continue
        enc = cfg.get("access_token_encrypted")
        if not enc:
            continue
        try:
            return decrypt_secret(str(enc))
        except Exception:
            continue
    if (settings.whatsapp_phone_number_id or "").strip() == pid:
        tok = (settings.whatsapp_api_token or "").strip()
        if tok:
            return tok
    return None


async def _message_already_exists(
    db: AsyncSession, tenant_id: uuid.UUID, wa_message_id: str
) -> bool:
    r = await db.execute(
        select(Message.id).where(
            Message.tenant_id == tenant_id,
            Message.source_channel_message_id == wa_message_id,
        ).limit(1)
    )
    return r.scalar_one_or_none() is not None


async def _process_inbound_message(
    db: AsyncSession,
    msg: WAInboundMessage,
    integration_job_id: uuid.UUID | None = None,
) -> dict:
    tenant_id = await _resolve_tenant_by_phone_number_id(db, msg.phone_number_id)
    if not tenant_id:
        logger.warning("WhatsApp webhook: no tenant for phone_number_id=%s", msg.phone_number_id)
        await emit_event(db, tenant_id or uuid.UUID(int=0), "integration_failed", "whatsapp", None,
                         {"reason": "tenant_not_found", "phone_number_id": msg.phone_number_id})
        return {"ok": False, "error": "tenant_not_found"}

    await apply_rls_tenant(db, tenant_id)

    if await _message_already_exists(db, tenant_id, msg.wa_message_id):
        return {"ok": True, "duplicate": True}

    text = (msg.text_body or "").strip() or None
    if not text and msg.media_id and (settings.openai_api_key or "").strip():
        wa_token = await _whatsapp_access_token_for_phone_number_id(db, msg.phone_number_id)
        if wa_token:
            try:
                from app.modules.transcription.service import transcribe_audio

                audio_bytes, dl_mime = await download_whatsapp_cloud_media(wa_token, msg.media_id)
                fname = "whatsapp_audio.ogg"
                mime = dl_mime or msg.media_mime_type
                if mime and "mpeg" in mime.lower():
                    fname = "whatsapp_audio.mp3"
                elif mime and "wav" in mime.lower():
                    fname = "whatsapp_audio.wav"
                elif mime and ("mp4" in mime.lower() or "m4a" in mime.lower()):
                    fname = "whatsapp_audio.m4a"
                text = (await transcribe_audio(audio_bytes, fname, mime, None)).strip() or None
            except Exception:
                logger.exception("WhatsApp Cloud audio transcription failed id=%s", msg.wa_message_id)
                text = None
    if not text:
        text = f"[{msg.message_type}]"

    phone = f"+{msg.from_phone}" if msg.from_phone and not msg.from_phone.startswith("+") else msg.from_phone
    client = await get_client_by_phone(db, tenant_id, phone)
    if not client:
        client = await create_client(
            db,
            tenant_id,
            ClientCreate(
                full_name=msg.sender_name,
                phone=phone,
                source_channel=WHATSAPP_CHANNEL,
            ),
        )
        await emit_event(db, tenant_id, "lead_created", "client", client.id, {"channel": WHATSAPP_CHANNEL})
    else:
        if msg.sender_name and not client.full_name:
            client.full_name = msg.sender_name
            await db.flush()

    conv = await get_conversation_by_client_channel(db, tenant_id, client.id, WHATSAPP_CHANNEL)
    is_new_conv = False
    if not conv:
        conv = await create_conversation(db, tenant_id, client.id, WHATSAPP_CHANNEL)
        is_new_conv = True
        await emit_event(db, tenant_id, "conversation_created", "conversation", conv.id, {"channel": WHATSAPP_CHANNEL})

    msg_obj = await create_message(
        db,
        tenant_id,
        conv.id,
        MessageCreate(text=text),
        sender_type=MessageSenderType.CLIENT,
        sender_id=client.id,
    )
    msg_obj.source_channel_message_id = msg.wa_message_id
    await db.flush()

    await emit_event(db, tenant_id, "message_received", "message", msg_obj.id, {"conversation_id": str(conv.id), "channel": WHATSAPP_CHANNEL})

    publish(
        inbox_channel(str(tenant_id)),
        {"type": "new_message", "conversation_id": str(conv.id), "client_id": str(client.id)},
    )

    # Reliability: when called from thin webhook path, we hand off AI to `heavy_ai_jobs`.
    if integration_job_id:
        from app.workers.celery_app import celery_app

        celery_app.send_task(
            "app.workers.integration_inbound.run_inbound_ai_pipeline_job",
            args=[str(integration_job_id), str(tenant_id), str(conv.id), text],
            queue="heavy_ai_jobs",
        )
    else:
        try:
            from app.modules.ai.pipeline import run_inbound_pipeline
            await run_inbound_pipeline(db, tenant_id, conv, text)
        except Exception:
            logger.exception("AI pipeline failed for WA message conv=%s", conv.id)

    return {
        "ok": True,
        "conversation_id": str(conv.id),
        "message_id": str(msg_obj.id),
        "tenant_id": str(tenant_id),
        "new_conversation": is_new_conv,
    }


async def _process_status_update(
    db: AsyncSession, status: WAStatusUpdate
) -> dict:
    tenant_id = await _resolve_tenant_by_phone_number_id(db, status.phone_number_id)
    if not tenant_id:
        return {"ok": False, "error": "tenant_not_found"}

    await apply_rls_tenant(db, tenant_id)

    r = await db.execute(
        select(Message).where(
            Message.tenant_id == tenant_id,
            Message.source_channel_message_id == status.wa_message_id,
        ).limit(1)
    )
    msg = r.scalar_one_or_none()
    if msg:
        msg.delivery_status = status.status
        await db.flush()

    if status.status == "failed" and status.error_code:
        await emit_event(
            db, tenant_id, "integration_failed", "whatsapp", None,
            {"wa_message_id": status.wa_message_id, "error_code": status.error_code, "error_title": status.error_title},
        )

    return {"ok": True, "status": status.status}


async def handle_whatsapp_webhook(db: AsyncSession, payload: dict) -> dict:
    """Process WhatsApp Cloud API webhook: inbound messages and delivery statuses."""
    messages, statuses = parse_webhook_payload(payload)

    results = []
    for msg in messages:
        try:
            r = await _process_inbound_message(db, msg)
            results.append(r)
        except Exception:
            logger.exception("Error processing WA inbound message %s", msg.wa_message_id)
            results.append({"ok": False, "error": "processing_error", "wa_message_id": msg.wa_message_id})

    for st in statuses:
        try:
            r = await _process_status_update(db, st)
            results.append(r)
        except Exception:
            logger.exception("Error processing WA status update %s", st.wa_message_id)

    return {"received": True, "processed": len(results)}


async def handle_email_inbound(
    db: AsyncSession,
    from_email: str,
    to_email: str,
    subject: str,
    text: str,
    integration_job_id: uuid.UUID | None = None,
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
    await apply_rls_tenant(db, tenant_id)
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

    # Reliability: heavy AI should run in a separate worker.
    if integration_job_id:
        from app.workers.celery_app import celery_app

        celery_app.send_task(
            "app.workers.integration_inbound.run_inbound_ai_pipeline_job",
            args=[str(integration_job_id), str(tenant_id), str(conv.id), body],
            queue="heavy_ai_jobs",
        )
    else:
        try:
            from app.modules.ai.pipeline import run_inbound_pipeline
            await run_inbound_pipeline(db, tenant_id, conv, body)
        except Exception:
            logger.exception("AI pipeline failed for email inbound conv=%s", conv.id)

    return {"ok": True, "conversation_id": str(conv.id), "message_id": str(msg.id)}


async def handle_telegram_inbound(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    inbound: TelegramInboundMessage,
    integration_job_id: uuid.UUID | None = None,
) -> dict:
    await apply_rls_tenant(db, tenant_id)
    text_body = (inbound.text or "").strip()
    file_id = inbound.voice_file_id or inbound.audio_file_id
    if not text_body and file_id and (settings.openai_api_key or "").strip():
        integ = await get_integration_by_provider(db, tenant_id, "telegram")
        cfg = integ.config if integ else None
        bot_enc = (cfg or {}).get("bot_token_encrypted")
        if bot_enc:
            try:
                from app.modules.transcription.service import transcribe_audio

                bot_token = decrypt_secret(str(bot_enc))
                raw, fname = await download_telegram_file_bytes(bot_token, file_id)
                text_body = (await transcribe_audio(raw, fname, None, None)).strip()
            except Exception:
                logger.exception("Telegram voice/audio transcription failed event=%s", inbound.external_event_id)
                text_body = ""
    if not text_body:
        text_body = "[voice]" if file_id else ""

    phone = inbound.from_user_id
    client = await get_client_by_phone(db, tenant_id, phone)
    if not client:
        client = await create_client(
            db,
            tenant_id,
            ClientCreate(
                full_name=inbound.from_username or f"tg_{inbound.from_user_id}",
                phone=phone,
                source_channel=TELEGRAM_CHANNEL,
            ),
        )

    conv = await get_conversation_by_client_channel(db, tenant_id, client.id, TELEGRAM_CHANNEL)
    if not conv:
        conv = await create_conversation(db, tenant_id, client.id, TELEGRAM_CHANNEL)

    msg = await create_message(
        db,
        tenant_id,
        conv.id,
        MessageCreate(text=text_body),
        sender_type=MessageSenderType.CLIENT,
        sender_id=client.id,
    )
    msg.source_channel_message_id = inbound.external_event_id
    await db.flush()

    publish(
        inbox_channel(str(tenant_id)),
        {"type": "new_message", "conversation_id": str(conv.id), "client_id": str(client.id)},
    )

    if integration_job_id:
        from app.workers.celery_app import celery_app

        celery_app.send_task(
            "app.workers.integration_inbound.run_inbound_ai_pipeline_job",
            args=[str(integration_job_id), str(tenant_id), str(conv.id), text_body],
            queue="heavy_ai_jobs",
        )
    return {"ok": True, "conversation_id": str(conv.id), "message_id": str(msg.id)}
