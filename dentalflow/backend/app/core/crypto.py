from __future__ import annotations

import base64
import hashlib
from typing import Tuple

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


def _derive_fernet_key(key_material: str) -> bytes:
    digest = hashlib.sha256(key_material.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _get_fernet() -> Fernet:
    material = settings.integration_crypto_key or settings.jwt_secret_key
    return Fernet(_derive_fernet_key(material))


def encrypt_secret(plaintext: str) -> str:
    if not plaintext:
        return ""
    token = _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")
    return f"v1:{token}"


def decrypt_secret(envelope: str) -> str:
    if not envelope:
        return ""
    if ":" not in envelope:
        return envelope
    version, token = envelope.split(":", 1)
    if version != "v1":
        raise ValueError(f"Unsupported encryption version: {version}")
    try:
        return _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Invalid encrypted secret") from exc


def mask_secret(secret: str) -> str:
    if not secret:
        return ""
    if len(secret) <= 4:
        return "*" * len(secret)
    return "*" * (len(secret) - 4) + secret[-4:]

