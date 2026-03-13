from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings


async def emit_analytics_event(
    db: AsyncSession,
    tenant_id: UUID | str,
    event_type: str,
    entity_type: str | None = None,
    entity_id: str | UUID | None = None,
    payload: dict[str, Any] | None = None,
) -> None:
    """Append an immutable analytics event. Used for dashboard and reporting."""
    created_at = datetime.now(timezone.utc)
    await db.execute(
        text("""
            INSERT INTO analytics_events (id, tenant_id, event_type, entity_type, entity_id, payload, created_at)
            VALUES (gen_random_uuid(), :tenant_id, :event_type, :entity_type, :entity_id, :payload::jsonb, :created_at)
        """),
        {
            "tenant_id": str(tenant_id),
            "event_type": event_type,
            "entity_type": entity_type,
            "entity_id": str(entity_id) if entity_id else None,
            "payload": __dump_payload(payload),
            "created_at": created_at,
        },
    )


def __dump_payload(payload: dict[str, Any] | None) -> str:
    if not payload:
        return "{}"
    import json
    return json.dumps(payload, default=str)
