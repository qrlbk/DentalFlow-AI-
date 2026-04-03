import logging
import ssl
import smtplib
import time
import uuid
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import httpx
from sqlalchemy import select

from app.core.config import settings
from app.core.retry_policy import compute_backoff_with_jitter, is_retryable_exception
from app.core.circuit_breaker import CircuitBreaker, CircuitBreakerOpen
from app.core.crypto import decrypt_secret
from app.core.database_sync import get_sync_session
from app.core.metrics import (
    external_api_fail_total,
    external_api_latency_seconds,
    integration_outbound_total,
)
from app.models.integration import Integration
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

SMTP_TIMEOUT = 30
META_GRAPH_URL = "https://graph.facebook.com/v18.0"


@celery_app.task(bind=True, max_retries=3)
def send_whatsapp_web_message(self, to_phone: str, body: str, tenant_id: str):
    """
    Send via unofficial WhatsApp Web bridge (Baileys). For testing only.
    """
    base = (settings.whatsapp_web_bridge_url or "").strip().rstrip("/")
    secret = (settings.whatsapp_web_bridge_secret or "").strip()
    if not base or not secret:
        logger.warning("WhatsApp Web bridge not configured — skipping send to %s", to_phone)
        return {"status": "skipped", "to": to_phone, "reason": "whatsapp_web_not_configured"}

    digits = (to_phone or "").strip().lstrip("+")
    if not digits:
        return {"status": "skipped", "to": to_phone, "reason": "empty_phone"}

    url = f"{base}/send"
    try:
        with httpx.Client(timeout=60.0) as client:
            r = client.post(
                url,
                json={"to": digits, "text": body},
                headers={"X-Bridge-Secret": secret, "Content-Type": "application/json"},
            )
            r.raise_for_status()
        integration_outbound_total.labels(
            provider="whatsapp_web", tenant_id=tenant_id or "", status="sent"
        ).inc()
        return {"status": "sent", "to": digits}
    except Exception as exc:
        logger.exception("WhatsApp Web send failed to %s", to_phone)
        integration_outbound_total.labels(
            provider="whatsapp_web", tenant_id=tenant_id or "", status="failed"
        ).inc()
        if is_retryable_exception(exc) and self.request.retries < self.max_retries:
            attempt_number = (self.request.retries or 0) + 1
            countdown = compute_backoff_with_jitter(attempt_number)
            raise self.retry(exc=exc, countdown=countdown)
        raise


def _get_active_integration_sync(tenant_id: str, provider: str) -> Integration | None:
    session = get_sync_session()
    try:
        tenant_uuid = uuid.UUID(tenant_id)
        row = session.execute(
            select(Integration).where(
                Integration.tenant_id == tenant_uuid,
                Integration.provider == provider,
                Integration.status == "active",
            ).limit(1)
        ).scalar_one_or_none()
        return row
    finally:
        session.close()


@celery_app.task(bind=True, max_retries=3)
def send_whatsapp_message(self, to_phone: str, body: str, tenant_id: str):
    """Send a text message via WhatsApp Cloud API (Meta Graph API)."""
    integration = _get_active_integration_sync(tenant_id, "whatsapp")
    cfg = integration.config if integration else {}
    phone_number_id = (cfg or {}).get("phone_number_id") or settings.whatsapp_phone_number_id
    enc = (cfg or {}).get("access_token_encrypted")
    access_token = decrypt_secret(enc) if isinstance(enc, str) and enc else settings.whatsapp_api_token
    if not phone_number_id or not access_token:
        logger.warning("WhatsApp not configured — skipping send to %s", to_phone)
        return {"status": "skipped", "to": to_phone, "reason": "whatsapp_not_configured"}

    tenant_key = tenant_id or "global"
    breaker = CircuitBreaker(provider="whatsapp_meta_graph", tenant_id=tenant_key)
    if not breaker.allow_request():
        logger.warning(
            "Circuit breaker OPEN for WhatsApp provider (tenant_id=%s). Fail-fast.",
            tenant_id,
        )
        if self.request.retries < self.max_retries:
            raise self.retry(
                exc=CircuitBreakerOpen("circuit_breaker_open"),
                countdown=int(settings.circuit_breaker_open_seconds),
            )
        raise CircuitBreakerOpen("circuit_breaker_open")

    url = f"{META_GRAPH_URL}/{phone_number_id}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone.lstrip("+"),
        "type": "text",
        "text": {"body": body},
    }
    try:
        with httpx.Client(timeout=30.0) as client:
            with external_api_latency_seconds.labels(provider="whatsapp").time():
                r = client.post(
                    url,
                    headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
                    json=payload,
                )
            r.raise_for_status()
            data = r.json()
            wa_message_id = None
            msgs = data.get("messages") or []
            if msgs:
                wa_message_id = msgs[0].get("id")
            breaker.record_success()
            integration_outbound_total.labels(
                provider="whatsapp", tenant_id=tenant_id or "", status="sent"
            ).inc()
            return {"status": "sent", "to": to_phone, "wa_message_id": wa_message_id}
    except Exception as exc:
        logger.exception("WhatsApp send failed to %s", to_phone)
        external_api_fail_total.labels(provider="whatsapp").inc()
        if isinstance(exc, CircuitBreakerOpen):
            if self.request.retries < self.max_retries:
                raise self.retry(exc=exc, countdown=int(settings.circuit_breaker_open_seconds))
            raise

        breaker.record_failure()
        if is_retryable_exception(exc) and self.request.retries < self.max_retries:
            attempt_number = (self.request.retries or 0) + 1
            countdown = compute_backoff_with_jitter(attempt_number)
            raise self.retry(exc=exc, countdown=countdown)
        integration_outbound_total.labels(
            provider="whatsapp", tenant_id=tenant_id or "", status="failed"
        ).inc()
        raise


@celery_app.task(bind=True, max_retries=3)
def send_telegram_message(self, chat_id: str, body: str, tenant_id: str):
    integration = _get_active_integration_sync(tenant_id, "telegram")
    cfg = integration.config if integration else {}
    bot_token_enc = (cfg or {}).get("bot_token_encrypted")
    bot_token = decrypt_secret(bot_token_enc) if isinstance(bot_token_enc, str) and bot_token_enc else ""
    if not bot_token:
        return {"status": "skipped", "to": chat_id, "reason": "telegram_not_configured"}
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {"chat_id": chat_id, "text": body}
    try:
        with httpx.Client(timeout=30.0) as client:
            # Simulate "typing..." for a more natural chat feel in Telegram.
            typing_url = f"https://api.telegram.org/bot{bot_token}/sendChatAction"
            try:
                client.post(typing_url, json={"chat_id": chat_id, "action": "typing"})
                delay_s = min(max(len((body or "").strip()) / 25.0, 0.7), 2.8)
                time.sleep(delay_s)
            except Exception:
                logger.debug("Telegram sendChatAction failed", exc_info=True)
            with external_api_latency_seconds.labels(provider="telegram").time():
                r = client.post(url, json=payload)
            r.raise_for_status()
            data = r.json()
            provider_message_id = None
            if isinstance(data, dict):
                provider_message_id = ((data.get("result") or {}).get("message_id"))
            integration_outbound_total.labels(
                provider="telegram", tenant_id=tenant_id or "", status="sent"
            ).inc()
            return {"status": "sent", "to": chat_id, "provider_message_id": provider_message_id}
    except Exception as exc:
        external_api_fail_total.labels(provider="telegram").inc()
        if is_retryable_exception(exc) and self.request.retries < self.max_retries:
            attempt_number = (self.request.retries or 0) + 1
            countdown = compute_backoff_with_jitter(attempt_number)
            raise self.retry(exc=exc, countdown=countdown, queue="outbound_retry")
        integration_outbound_total.labels(
            provider="telegram", tenant_id=tenant_id or "", status="failed"
        ).inc()
        raise


@celery_app.task(bind=True, max_retries=3)
def send_email_message(self, to_email: str, subject: str, body: str, tenant_id: str):
    """Send email via SMTP from settings."""
    if not settings.smtp_host:
        return {"status": "skipped", "to": to_email, "reason": "SMTP not configured"}
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from_email
        msg["To"] = to_email
        msg.attach(MIMEText(body, "plain", "utf-8"))
        context = ssl.create_default_context()
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=SMTP_TIMEOUT) as server:
            server.starttls(context=context)
            if settings.smtp_user and settings.smtp_password:
                server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.smtp_from_email, [to_email], msg.as_string())
        return {"status": "sent", "to": to_email}
    except Exception as exc:
        if is_retryable_exception(exc) and self.request.retries < self.max_retries:
            attempt_number = (self.request.retries or 0) + 1
            countdown = compute_backoff_with_jitter(attempt_number)
            raise self.retry(exc=exc, countdown=countdown)
        raise
