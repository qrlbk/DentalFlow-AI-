"""Celery app for async tasks (reminders, followups, AI, messaging).

Monitoring: run Flower with `celery -A app.workers.celery_app flower` for worker/dashboard.
Sentry: set SENTRY_DSN in env and init sentry_sdk in main.py for error tracking.
"""
from celery import Celery
from kombu import Exchange, Queue

from app.core.config import settings

celery_app = Celery(
    "dentalflow",
    broker=settings.celery_broker_url,
    backend=settings.redis_url,
    include=[
        "app.workers.messaging",
        "app.workers.ai_tasks",
        "app.workers.integration_inbound",
        "app.workers.reminders",
        "app.workers.followup",
        "app.workers.analytics",
        "app.workers.confirmation",
        "app.workers.session_expiry",
        "app.workers.integration_reaper",
    ],
)
celery_app.conf.update(
    # Multi-queue rollout safety:
    # legacy tasks that don't specify `queue=` must still land in a queue
    # that some worker is consuming. We route them to outbound_sending by default.
    task_default_queue="outbound_sending",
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
    task_queues=(
        Queue("inbound_webhooks", Exchange("inbound_webhooks"), routing_key="inbound_webhooks"),
        Queue("inbound_processing", Exchange("inbound_processing"), routing_key="inbound_processing"),
        Queue("outbound_sending", Exchange("outbound_sending"), routing_key="outbound_sending"),
        Queue("outbound_retry", Exchange("outbound_retry"), routing_key="outbound_retry"),
        Queue("heavy_ai_jobs", Exchange("heavy_ai_jobs"), routing_key="heavy_ai_jobs"),
    ),
    task_routes={
        # Outbound comms
        "app.workers.messaging.send_whatsapp_message": {"queue": "outbound_sending", "routing_key": "outbound_sending"},
        "app.workers.messaging.send_whatsapp_web_message": {"queue": "outbound_sending", "routing_key": "outbound_sending"},
        "app.workers.messaging.send_email_message": {"queue": "outbound_sending", "routing_key": "outbound_sending"},
        "app.workers.confirmation.send_booking_confirmation": {"queue": "outbound_sending", "routing_key": "outbound_sending"},
        "app.workers.confirmation.send_reschedule_confirmation": {"queue": "outbound_sending", "routing_key": "outbound_sending"},
        "app.workers.confirmation.send_cancellation_confirmation": {"queue": "outbound_sending", "routing_key": "outbound_sending"},
        "app.workers.reminders.send_reminder": {"queue": "outbound_sending", "routing_key": "outbound_sending"},
        "app.workers.followup.run_followup_automation": {"queue": "outbound_sending", "routing_key": "outbound_sending"},

        # Periodic triggers (beat)
        "app.workers.reminders.schedule_reminders": {"queue": "outbound_sending", "routing_key": "outbound_sending"},
        "app.workers.followup.schedule_followups": {"queue": "outbound_sending", "routing_key": "outbound_sending"},
        "app.workers.followup.schedule_post_visit_followups": {"queue": "outbound_sending", "routing_key": "outbound_sending"},
        "app.workers.session_expiry.expire_stale_booking_sessions": {"queue": "outbound_sending", "routing_key": "outbound_sending"},

        # Heavy AI (if enqueued by future work)
        "app.workers.ai_tasks.run_ai_classification": {"queue": "heavy_ai_jobs", "routing_key": "heavy_ai_jobs"},
        "app.workers.ai_tasks.run_ai_summary": {"queue": "heavy_ai_jobs", "routing_key": "heavy_ai_jobs"},
        "app.workers.ai_tasks.run_ai_suggested_reply": {"queue": "heavy_ai_jobs", "routing_key": "heavy_ai_jobs"},

        # Inbound reliability layer
        "app.workers.integration_inbound.process_whatsapp_inbound_message_job": {
            "queue": "inbound_processing",
            "routing_key": "inbound_processing",
        },
        "app.workers.integration_inbound.process_whatsapp_status_updates_job": {
            "queue": "inbound_processing",
            "routing_key": "inbound_processing",
        },
        "app.workers.integration_inbound.process_email_inbound_job": {
            "queue": "inbound_processing",
            "routing_key": "inbound_processing",
        },
        "app.workers.integration_inbound.process_telegram_inbound_job": {
            "queue": "inbound_processing",
            "routing_key": "inbound_processing",
        },
        "app.workers.integration_inbound.run_inbound_ai_pipeline_job": {
            "queue": "heavy_ai_jobs",
            "routing_key": "heavy_ai_jobs",
        },

        "app.workers.integration_reaper.reap_stuck_integration_jobs": {
            "queue": "inbound_processing",
            "routing_key": "inbound_processing",
        },
    },
    beat_schedule={
        "reap-integration-jobs-every-60s": {
            "task": "app.workers.integration_reaper.reap_stuck_integration_jobs",
            "schedule": settings.integration_job_reaper_interval_seconds,
        },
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
