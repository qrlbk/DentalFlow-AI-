import uuid
from datetime import datetime, timezone
from typing import Any

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dead_letter_job import DeadLetterJob


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


async def create_dead_letter_job(
    db: AsyncSession,
    *,
    integration_job_id: uuid.UUID | None,
    tenant_id: uuid.UUID | None,
    provider: str,
    job_type: str,
    queue_name: str,
    external_event_id: str | None = None,
    correlation_id: str | None = None,
    failure_reason: str | None = None,
    failure_class: str | None = None,
    retry_count: int = 0,
    payload_sanitized: dict[str, Any] | None = None,
    headers_subset: dict[str, Any] | None = None,
) -> DeadLetterJob:
    """
    Insert a terminal failure record.

    This is intended to be called once we decide a job is terminal (no more retries).
    """

    now = _utc_now()
    job = DeadLetterJob(
        integration_job_id=integration_job_id,
        tenant_id=tenant_id,
        provider=provider,
        job_type=job_type,
        queue_name=queue_name,
        external_event_id=external_event_id,
        correlation_id=correlation_id,
        failure_reason=failure_reason,
        failure_class=failure_class,
        retry_count=retry_count,
        first_failed_at=now,
        last_failed_at=now,
        next_replay_allowed_at=None,
        status="dead",
        payload_sanitized=payload_sanitized,
        headers_subset=headers_subset,
        created_at=now,
    )
    db.add(job)
    await db.flush()
    return job

