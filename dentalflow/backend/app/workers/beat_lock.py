"""Redis-based lock for Celery Beat periodic tasks to avoid duplicate runs when multiple beat instances exist."""
from contextlib import contextmanager
from typing import Iterator

from app.core.config import settings


@contextmanager
def beat_lock(lock_name: str, ttl_seconds: int = 55) -> Iterator[bool]:
    """
    Try to acquire a Redis lock. Yields True if acquired, False otherwise.
    Lock is released when the block exits (or expires after ttl_seconds).
    """
    acquired = False
    try:
        import redis
        r = redis.from_url(settings.redis_url, decode_responses=True)
        key = f"celery_beat:{lock_name}"
        acquired = r.set(key, "1", nx=True, ex=ttl_seconds)
        yield acquired
    except Exception:
        yield False
    finally:
        if acquired:
            try:
                r = redis.from_url(settings.redis_url, decode_responses=True)
                r.delete(f"celery_beat:{lock_name}")
            except Exception:
                pass
