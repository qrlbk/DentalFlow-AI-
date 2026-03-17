"""Async Redis client for rate limiting and JWT blocklist. Initialized at app startup."""
from typing import Optional

_redis: Optional["Redis"] = None


def get_redis():
    """Return the global async Redis client, or None if not connected."""
    return _redis


async def init_redis(url: str) -> Optional["Redis"]:
    """Create and store async Redis connection. Call from app lifespan."""
    global _redis
    try:
        from redis.asyncio import Redis
        _redis = Redis.from_url(url, decode_responses=True)
        await _redis.ping()
        return _redis
    except Exception:
        _redis = None
        return None


async def close_redis() -> None:
    """Close Redis connection. Call from app lifespan shutdown."""
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None
