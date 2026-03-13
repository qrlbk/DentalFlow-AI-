"""In-memory rate limiter by client IP. Sliding window; skip /health and OPTIONS."""
import time
from collections import deque
from typing import Deque, Dict

# key -> deque of timestamps (request times in the window)
_store: Dict[str, Deque[float]] = {}


def _get_client_ip(request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host or "unknown"
    return "unknown"


def is_rate_limited(
    key: str,
    max_requests: int,
    window_seconds: float,
    now: float | None = None,
) -> tuple[bool, int]:
    """
    Record a request and return (is_limited, retry_after_seconds).
    Prunes timestamps outside the window from the deque. Uses wall clock time.
    """
    now = now or time.time()
    if key not in _store:
        _store[key] = deque()
    q = _store[key]
    # Drop timestamps older than (now - window_seconds)
    while q and q[0] < now - window_seconds:
        q.popleft()
    if len(q) >= max_requests:
        # Retry after the oldest request in window exits the window
        retry_after = int(window_seconds - (now - q[0])) if q else window_seconds
        retry_after = max(1, min(retry_after, int(window_seconds)))
        return True, retry_after
    q.append(now)
    return False, 0
