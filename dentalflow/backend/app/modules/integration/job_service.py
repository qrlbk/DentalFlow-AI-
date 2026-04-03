import uuid
from datetime import datetime, timezone
from typing import Any

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.integration_job import IntegrationJob


JOB_STATE_PENDING = "pending"
JOB_STATE_PROCESSING = "processing"
JOB_STATE_DONE = "done"
JOB_STATE_FAILED = "failed"
JOB_STATE_DEAD_LETTERED = "dead_lettered"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


async def create_integration_job(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID | None,
    provider: str,
    job_type: str,
    queue_name: str,
    external_event_id: str | None = None,
    correlation_id: str | None = None,
    payload_sanitized: dict[str, Any] | None = None,
    headers_subset: dict[str, Any] | None = None,
) -> IntegrationJob:
    """
    Create job in `pending` state.

    If dedupe fields are provided, this function becomes idempotent by unique constraint:
    (provider, tenant_id, external_event_id).
    """

    job = IntegrationJob(
        tenant_id=tenant_id,
        provider=provider,
        job_type=job_type,
        queue_name=queue_name,
        external_event_id=external_event_id,
        correlation_id=correlation_id,
        payload_sanitized=payload_sanitized,
        headers_subset=headers_subset,
        state=JOB_STATE_PENDING,
        attempts=0,
        next_retry_at=None,
        last_error=None,
        last_error_class=None,
        last_error_at=None,
        last_heartbeat_at=_utc_now(),
    )

    db.add(job)
    try:
        await db.flush()
        return job
    except sa.exc.IntegrityError:
        await db.rollback()
        if not external_event_id:
            raise
        # Fetch existing job for the same dedupe key.
        r = await db.execute(
            sa.select(IntegrationJob).where(
                IntegrationJob.provider == provider,
                IntegrationJob.tenant_id == tenant_id,
                IntegrationJob.external_event_id == external_event_id,
            )
        )
        existing = r.scalar_one_or_none()
        if not existing:
            raise
        return existing


async def touch_integration_job(db: AsyncSession, job_id: uuid.UUID) -> None:
    await db.execute(
        sa.update(IntegrationJob)
        .where(IntegrationJob.id == job_id)
        .values(last_heartbeat_at=_utc_now())
    )
    await db.flush()


async def set_integration_job_processing(
    db: AsyncSession,
    job_id: uuid.UUID,
) -> None:
    await db.execute(
        sa.update(IntegrationJob)
        .where(IntegrationJob.id == job_id)
        .values(state=JOB_STATE_PROCESSING, last_heartbeat_at=_utc_now())
    )
    await db.flush()


async def set_integration_job_done(
    db: AsyncSession,
    job_id: uuid.UUID,
) -> None:
    await db.execute(
        sa.update(IntegrationJob)
        .where(IntegrationJob.id == job_id)
        .values(state=JOB_STATE_DONE, last_heartbeat_at=_utc_now(), next_retry_at=None)
    )
    await db.flush()


async def set_integration_job_failed(
    db: AsyncSession,
    job_id: uuid.UUID,
    *,
    exc: Exception,
    attempt_number: int,
    next_retry_at: datetime | None,
    failure_class: str | None = None,
) -> None:
    await db.execute(
        sa.update(IntegrationJob)
        .where(IntegrationJob.id == job_id)
        .values(
            state=JOB_STATE_FAILED,
            attempts=attempt_number,
            last_error=str(exc),
            last_error_class=failure_class or type(exc).__name__,
            last_error_at=_utc_now(),
            next_retry_at=next_retry_at,
            last_heartbeat_at=_utc_now(),
        )
    )
    await db.flush()


async def set_integration_job_dead_lettered(
    db: AsyncSession,
    job_id: uuid.UUID,
    *,
    exc: Exception,
    next_replay_allowed_at: datetime | None,
    failure_class: str | None = None,
) -> None:
    await db.execute(
        sa.update(IntegrationJob)
        .where(IntegrationJob.id == job_id)
        .values(
            state=JOB_STATE_DEAD_LETTERED,
            last_error=str(exc),
            last_error_class=failure_class or type(exc).__name__,
            last_error_at=_utc_now(),
            next_retry_at=None,
            last_heartbeat_at=_utc_now(),
        )
    )
    await db.flush()

