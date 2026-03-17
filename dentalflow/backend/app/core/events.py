"""Domain events: emit and subscribe for decoupled side effects (reminders, analytics, automations)."""
import logging
from typing import Any, Callable, Awaitable

from app.core.database import AsyncSession

logger = logging.getLogger(__name__)
_handlers: list[tuple[str, Callable[..., Awaitable[None]]]] = []


def subscribe(event_type: str, handler: Callable[..., Awaitable[None]]) -> None:
    _handlers.append((event_type, handler))


async def emit_domain_event(
    db: AsyncSession,
    event_type: str,
    payload: dict[str, Any] | None = None,
) -> None:
    """Emit after commit; handlers run async. Call from service after db.flush/commit."""
    for et, handler in _handlers:
        if et == event_type:
            try:
                await handler(db, event_type, payload or {})
            except Exception:
                logger.exception("Event handler failed: %s", et)
