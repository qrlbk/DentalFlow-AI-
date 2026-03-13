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
    ],
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    beat_schedule={
        "reminders-every-minute": {
            "task": "app.workers.reminders.schedule_reminders",
            "schedule": 60.0,
        },
        "followups-every-5min": {
            "task": "app.workers.followup.schedule_followups",
            "schedule": 300.0,
        },
    },
)
