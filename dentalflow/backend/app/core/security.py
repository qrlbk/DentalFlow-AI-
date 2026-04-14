import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import logging

import bcrypt
from jose import JWTError, jwt

from .config import settings

logger = logging.getLogger(__name__)

# Reserved JWT claims that must not be overwritten by extra_claims
_RESERVED_CLAIMS = frozenset({"sub", "exp", "iat", "type", "role", "jti", "tenant_id", "branch_id"})

# Lazy sync Redis for JWT blocklist (used by decode_token)
_redis_blocklist = None


def _get_redis_blocklist():
    global _redis_blocklist
    if _redis_blocklist is None and settings.redis_url:
        try:
            import redis
            _redis_blocklist = redis.from_url(settings.redis_url, decode_responses=True)
        except Exception:
            pass
    return _redis_blocklist


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8") if isinstance(hashed_password, str) else hashed_password,
    )


def get_password_hash(password: str) -> str:
    # bcrypt has a 72-byte limit
    pwd_bytes = password.encode("utf-8")
    if len(pwd_bytes) > 72:
        pwd_bytes = pwd_bytes[:72]
    return bcrypt.hashpw(pwd_bytes, bcrypt.gensalt()).decode("utf-8")


def create_access_token(
    subject: str | int,
    tenant_id: str | int | None = None,
    role: str | None = None,
    branch_id: str | int | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.jwt_access_token_expire_minutes
    )
    to_encode: dict[str, Any] = {
        "sub": str(subject),
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "access",
        "jti": str(uuid.uuid4()),
    }
    if tenant_id is not None:
        to_encode["tenant_id"] = str(tenant_id)
    if role is not None:
        to_encode["role"] = role
    if branch_id is not None:
        to_encode["branch_id"] = str(branch_id)
    if extra_claims:
        filtered = {k: v for k, v in extra_claims.items() if k not in _RESERVED_CLAIMS}
        to_encode.update(filtered)
    return jwt.encode(
        to_encode,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def create_refresh_token(subject: str | int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        days=settings.jwt_refresh_token_expire_days
    )
    to_encode = {
        "sub": str(subject),
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "refresh",
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(
        to_encode,
        settings.jwt_refresh_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_token(token: str) -> dict[str, Any] | None:
    """Decode and validate access token only. Rejects other token types and revoked jti."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        if payload.get("type") != "access":
            return None
        jti = payload.get("jti")
        if jti:
            r = _get_redis_blocklist()
            if r is not None:
                try:
                    if r.sismember("jwt:blocklist", jti):
                        return None
                except Exception as e:
                    logger.warning("JWT blocklist check failed (fail-open): %s", e)
        return payload
    except JWTError:
        return None


# Widget session token: JWT with client_id + tenant_id only, short expiry (no user auth)
WIDGET_SESSION_EXPIRE_HOURS = 24


def create_widget_session_token(client_id: str | None, tenant_id: str | None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=WIDGET_SESSION_EXPIRE_HOURS)
    to_encode: dict[str, Any] = {
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "widget_session",
        "jti": str(uuid.uuid4()),
    }
    if client_id is not None:
        to_encode["client_id"] = str(client_id)
    if tenant_id is not None:
        to_encode["tenant_id"] = str(tenant_id)
    return jwt.encode(
        to_encode,
        settings.jwt_widget_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_widget_session_token(token: str) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_widget_secret,
            algorithms=[settings.jwt_algorithm],
        )
        if payload.get("type") != "widget_session":
            return None
        return payload
    except JWTError:
        return None


# Password reset token: JWT with type "password_reset", 1 hour expiry
PASSWORD_RESET_EXPIRE_HOURS = 1


def create_password_reset_token(subject: str | int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=PASSWORD_RESET_EXPIRE_HOURS)
    to_encode = {
        "sub": str(subject),
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "password_reset",
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(
        to_encode,
        settings.jwt_reset_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_password_reset_token(token: str) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_reset_secret,
            algorithms=[settings.jwt_algorithm],
        )
        if payload.get("type") != "password_reset":
            return None
        return payload
    except JWTError:
        return None


def revoke_access_token_jti_from_raw(raw_token: str | None) -> None:
    """Add access token jti to Redis blocklist (logout). Ignores invalid/expired tokens."""
    if not raw_token:
        return
    try:
        payload = jwt.decode(
            raw_token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"verify_exp": False},
        )
        if payload.get("type") != "access":
            return
        jti = payload.get("jti")
        if not jti:
            return
        r = _get_redis_blocklist()
        if r is not None:
            try:
                r.sadd("jwt:blocklist", jti)
            except Exception as e:
                logger.warning("Failed to add jti to blocklist: %s", e)
    except JWTError:
        return


def decode_refresh_token(token: str) -> dict[str, Any] | None:
    """Decode refresh token only. Uses jwt_refresh_secret."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_refresh_secret,
            algorithms=[settings.jwt_algorithm],
        )
        if payload.get("type") != "refresh":
            return None
        return payload
    except JWTError:
        return None
