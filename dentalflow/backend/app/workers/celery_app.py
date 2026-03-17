"""Celery app for async tasks (reminders, followups, AI, messaging).

Monitoring: run Flower with `celery -A app.workers.celery_app flower` for worker/dashboard.
Sentry: set SENTRY_DSN in env and init sentry_sdk in main.py for error tracking.
"""
from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "dentalflow",
    broker=settings.celery_broker_url,
    backend=settings.redis_url,
    include=[
        "app.workers.messaging",
        "app.workers.ai_tasks",
        "app.workers.reminders",
        "app.workers.followup",
        "app.workers.analytics",
        "app.workers.confirmation",
        "app.workers.session_expiry",
    ],
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_time_limit=300,
    task_soft_time_limit=240,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "reminders-every-minute": {
            "task": "app.workers.reminders.schedule_reminders",
            "schedule": 60.0,
        },
        "followups-every-5min": {
            "task": "app.workers.followup.schedule_followups",
            "schedule": 300.0,
        },
        "post-visit-followups-daily": {
            "task": "app.workers.followup.schedule_post_visit_followups",
            "schedule": 86400.0,
        },
        "expire-booking-sessions-every-5min": {
            "task": "app.workers.session_expiry.expire_stale_booking_sessions",
            "schedule": 300.0,
        },
    },
)
