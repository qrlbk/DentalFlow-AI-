from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import settings
from app.core.database import async_session_factory
from app.models.dead_letter_job import DeadLetterJob
from app.models.integration_job import IntegrationJob
from app.modules.integration.dlq_service import create_dead_letter_job
from app.modules.integration.job_service import set_integration_job_dead_lettered
from app.workers.async_runner import run_async_task
from app.workers.celery_app import celery_app


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _run_async(coro):
    return run_async_task(coro)


@celery_app.task(bind=True, max_retries=1)
def reap_stuck_integration_jobs(self):
    """
    Periodically find jobs that stayed in `processing` without heartbeat
    and move them to `dead_letter_jobs`.
    """

    async def _runner() -> None:
        cutoff = _utc_now() - timedelta(seconds=settings.integration_job_stuck_seconds)
        async with async_session_factory() as db:
            r = await db.execute(
                select(IntegrationJob).where(
                    IntegrationJob.state == "processing",
                    IntegrationJob.last_heartbeat_at.isnot(None),
                    IntegrationJob.last_heartbeat_at < cutoff,
                ).limit(500)
            )
            jobs = list(r.scalars().all())

            for job in jobs:
                existing_dlq = await db.execute(
                    select(DeadLetterJob.id).where(DeadLetterJob.integration_job_id == job.id).limit(1)
                )
                if existing_dlq.scalar_one_or_none():
                    continue

                exc = TimeoutError("integration_job_stuck")
                await set_integration_job_dead_lettered(
                    db,
                    job.id,
                    exc=exc,
                    next_replay_allowed_at=None,
                    failure_class="ReaperTimeout",
                )
                await create_dead_letter_job(
                    db,
                    integration_job_id=job.id,
                    tenant_id=job.tenant_id,
                    provider=job.provider,
                    job_type=job.job_type,
                    queue_name=job.queue_name,
                    external_event_id=job.external_event_id,
                    correlation_id=job.correlation_id,
                    failure_reason="integration_job_stuck",
                    failure_class="ReaperTimeout",
                    retry_count=job.attempts,
                    payload_sanitized=job.payload_sanitized,
                    headers_subset=job.headers_subset,
                )

            await db.commit()

    _run_async(_runner())

