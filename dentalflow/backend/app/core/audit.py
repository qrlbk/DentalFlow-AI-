"""Audit log: write to audit_logs table for important actions."""
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.core.pii import mask_pii_dict


def get_client_ip(request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for") if request else None
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request and request.client:
        return request.client.host
    return None


async def log(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    action: str,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    old_value: dict[str, Any] | None = None,
    new_value: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        tenant_id=tenant_id,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        old_value=mask_pii_dict(old_value) if old_value else None,
        new_value=mask_pii_dict(new_value) if new_value else None,
        ip_address=ip_address,
    )
    db.add(entry)
    await db.flush()
    return entry
