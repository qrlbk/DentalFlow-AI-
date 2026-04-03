"""
Single asyncio event loop per Celery worker process.

asyncpg / SQLAlchemy async connections must stay on one loop for the lifetime of
the process. Using asyncio.run() per task closes the loop and leaves the global
engine's pool bound to a dead loop → "Future attached to a different loop".
"""

from __future__ import annotations

import asyncio
from typing import Any, Coroutine, TypeVar

T = TypeVar("T")

_worker_loop: asyncio.AbstractEventLoop | None = None


def run_async_task(coro: Coroutine[Any, Any, T]) -> T:
    global _worker_loop
    if _worker_loop is None or _worker_loop.is_closed():
        _worker_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_worker_loop)
    return _worker_loop.run_until_complete(coro)
