from __future__ import annotations

import time
from dataclasses import dataclass

from app.core.config import settings


class CircuitBreakerOpen(Exception):
    """Raised when circuit breaker is open and call must fail-fast."""


@dataclass(frozen=True)
class CircuitBreakerKey:
    provider: str
    tenant_id: str

    @property
    def failures_key(self) -> str:
        # Keep it simple for Phase 1: a counter with TTL.
        return f"cb:{self.provider}:{self.tenant_id}:failures"


class CircuitBreaker:
    """
    Minimal Redis-backed circuit breaker (counter with TTL).

    - closed: failures < threshold
    - open: failures >= threshold (disallow calls) until TTL expires

    This is intentionally small for Phase 1. Half-open behavior can be added later.
    """

    def __init__(self, *, provider: str, tenant_id: str):
        self.key = CircuitBreakerKey(provider=provider, tenant_id=tenant_id)

        import redis

        # sync client is fine here: messaging tasks are sync
        self._redis = redis.from_url(settings.redis_url, decode_responses=True)

    def allow_request(self) -> bool:
        try:
            raw = self._redis.get(self.key.failures_key)
            failures = int(raw) if raw else 0
            return failures < settings.circuit_breaker_failure_threshold
        except Exception:
            # If Redis is down, don't block the pipeline.
            return True

    def record_success(self) -> None:
        try:
            self._redis.delete(self.key.failures_key)
        except Exception:
            pass

    def record_failure(self) -> None:
        try:
            pipe = self._redis.pipeline()
            pipe.incr(self.key.failures_key)
            pipe.expire(self.key.failures_key, int(settings.circuit_breaker_open_seconds) + 1)
            pipe.execute()
        except Exception:
            # Don't break the caller because circuit breaker couldn't update.
            pass


def collect_circuit_breaker_metrics():
    """
    Scan Redis for circuit breaker keys and return
    a list of (provider, tenant_id, failures, is_open).
    """
    try:
        import redis

        r = redis.from_url(settings.redis_url, decode_responses=True)
        keys = r.keys("cb:*:*:failures")
        metrics: list[tuple[str, str, int, bool]] = []
        if not keys:
            return metrics
        values = r.mget(keys)
        threshold = settings.circuit_breaker_failure_threshold
        for key, raw in zip(keys, values):
            try:
                _prefix, provider, tenant_id, _suffix = key.split(":", 3)
            except ValueError:
                continue
            failures = int(raw) if raw else 0
            is_open = failures >= threshold
            metrics.append((provider, tenant_id, failures, is_open))
        return metrics
    except Exception:
        return []


