"""Redis-based rate limiter by client IP. Sliding window per endpoint group."""
import time
import uuid
from collections import deque
from typing import Deque, Dict, Optional, Tuple

from app.core.config import settings

# In-memory fallback when Redis is unavailable
_memory_store: Dict[str, Deque[float]] = {}


def _get_client_ip(request) -> str:
    """Client IP; use X-Forwarded-For ONLY when direct connection is from a trusted proxy."""
    client_host = request.client.host if request.client else None
    trusted = {s.strip() for s in (settings.trusted_proxies or "").split(",") if s.strip()}
    forwarded = request.headers.get("x-forwarded-for")
    if trusted and client_host and client_host in trusted and forwarded:
        return forwarded.split(",")[0].strip()
    return client_host or "unknown"


def _endpoint_group(path: str) -> str:
    if path in ("/health", "/metrics"):
        return "health"
    if path in (
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/auth/forgot-password",
        "/api/v1/auth/reset-password",
    ):
        # Stricter limits only for brute-force sensitive auth endpoints.
        return "auth_sensitive"
    if path.startswith("/api/v1/auth"):
        # Keep other auth endpoints (refresh/me/logout) on the default bucket.
        return "default"
    if path == "/api/v1/widget/init":
        return "widget"
    if path.startswith("/api/v1/integration/webhook/whatsapp"):
        return "integration_webhook"
    if path.startswith("/api/v1/integrations/webhook/"):
        return "integration_webhook"
    if path.startswith("/api/v1/integrations/whatsapp-web/"):
        return "integration_webhook"
    if path.startswith("/api/v1/integration/email/inbound"):
        return "integration_webhook"
    return "default"


def get_rate_limit_config(path: str) -> Optional[Tuple[int, int]]:
    """
    Return (max_requests, window_seconds) for path, or None to skip rate limiting.
    """
    group = _endpoint_group(path)
    if group == "health":
        return None
    if group == "auth_sensitive":
        return (settings.rate_limit_auth_requests, settings.rate_limit_auth_window_seconds)
    if group == "widget":
        return (settings.rate_limit_widget_requests, settings.rate_limit_widget_window_seconds)
    if group == "integration_webhook":
        return (
            settings.rate_limit_integration_webhook_requests,
            settings.rate_limit_integration_webhook_window_seconds,
        )
    return (settings.rate_limit_requests, settings.rate_limit_window_seconds)


async def is_rate_limited_redis(
    redis,
    key: str,
    max_requests: int,
    window_seconds: float,
    now: float | None = None,
) -> Tuple[bool, int]:
    """
    Sliding window in Redis (sorted set). Record request, return (is_limited, retry_after_seconds).
    When over limit, remove the request we just added so we don't count it.
    """
    now = now or time.time()
    window = float(window_seconds)
    rkey = f"rl:{key}"
    member = f"{now}:{uuid.uuid4().hex}"
    pipe = redis.pipeline()
    pipe.zremrangebyscore(rkey, 0, now - window)
    pipe.zadd(rkey, {member: now})
    pipe.zcard(rkey)
    pipe.expire(rkey, int(window) + 1)
    results = await pipe.execute()
    count = results[2]
    if count > max_requests:
        await redis.zrem(rkey, member)
        oldest = await redis.zrange(rkey, 0, 0, withscores=True)
        retry_after = int(window - (now - (oldest[0][1] if oldest else now))) if oldest else int(window)
        retry_after = max(1, min(retry_after, int(window)))
        return True, retry_after
    return False, 0


def is_rate_limited(
    key: str,
    max_requests: int,
    window_seconds: float,
    now: float | None = None,
) -> tuple[bool, int]:
    """In-memory fallback when Redis is unavailable."""
    now = now or time.time()
    if key not in _memory_store:
        _memory_store[key] = deque()
    q = _memory_store[key]
    while q and q[0] < now - window_seconds:
        q.popleft()
    if len(q) >= max_requests:
        retry_after = int(window_seconds - (now - q[0])) if q else int(window_seconds)
        retry_after = max(1, min(retry_after, int(window_seconds)))
        return True, retry_after
    q.append(now)
    return False, 0
