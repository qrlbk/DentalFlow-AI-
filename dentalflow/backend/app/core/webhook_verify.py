"""Webhook signature verification for WhatsApp and email inbound."""
import hmac
import hashlib
import logging
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


def verify_whatsapp_signature(payload_body: bytes, signature_header: Optional[str]) -> bool:
    """
    Verify WhatsApp Cloud API X-Hub-Signature-256.
    signature_header format: "sha256=<hex>"
    In production, whatsapp_app_secret MUST be set; otherwise verification fails.
    In dev, if secret is unset, allow for convenience.
    """
    if not settings.whatsapp_app_secret:
        if settings.environment == "production":
            logger.error("whatsapp_app_secret not set in production — rejecting webhook")
            return False
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = signature_header.replace("sha256=", "").strip().lower()
    computed = hmac.new(
        settings.whatsapp_app_secret.encode("utf-8"),
        payload_body,
        hashlib.sha256,
    ).hexdigest().lower()
    return hmac.compare_digest(computed, expected)


def verify_email_inbound_auth(auth_header: Optional[str]) -> bool:
    """
    Verify email inbound webhook: when email_inbound_webhook_secret is set,
    Bearer token must match. In production, secret MUST be set.
    """
    if not settings.email_inbound_webhook_secret:
        if settings.environment == "production":
            logger.error("email_inbound_webhook_secret not set in production — rejecting webhook")
            return False
        return True
    if not auth_header or not auth_header.lower().startswith("bearer "):
        return False
    token = auth_header[7:].strip()
    return hmac.compare_digest(token, settings.email_inbound_webhook_secret)
