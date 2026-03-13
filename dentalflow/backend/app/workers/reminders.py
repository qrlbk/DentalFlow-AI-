from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.email import send_email_sync
from app.core.database_sync import get_sync_session
from app.models.notification import Reminder
from app.models.scheduling import Appointment
from app.models.client import Client
from app.models.enums import ReminderStatus
from app.workers.celery_app import celery_app


@celery_app.task(bind=True, max_retries=2)
def send_reminder(self, reminder_id: str, tenant_id: str):
    """Load reminder, get client email from appointment, send email, update status."""
    session: Session = get_sync_session()
    try:
        r = session.execute(
            select(Reminder).where(
                Reminder.id == UUID(reminder_id),
                Reminder.tenant_id == UUID(tenant_id),
                Reminder.status == ReminderStatus.PENDING,
            )
        )
        reminder = r.scalar_one_or_none()
        if not reminder:
            return {"reminder_id": reminder_id, "sent": False, "reason": "not_found_or_already_sent"}
        appt = session.execute(
            select(Appointment).where(Appointment.id == reminder.appointment_id)
        ).scalar_one_or_none()
        if not appt:
            reminder.status = ReminderStatus.CANCELLED
            session.commit()
            return {"reminder_id": reminder_id, "sent": False, "reason": "appointment_not_found"}
        client = session.execute(
            select(Client).where(Client.id == appt.client_id)
        ).scalar_one_or_none()
        if not client or not client.email:
            reminder.status = ReminderStatus.CANCELLED
            session.commit()
            return {"reminder_id": reminder_id, "sent": False, "reason": "no_email"}
        subject = "Appointment reminder"
        body = f"Your appointment is scheduled for {appt.start_at}. Please arrive on time."
        if send_email_sync(client.email, subject, body):
            reminder.status = ReminderStatus.SENT
            reminder.sent_at = datetime.utcnow()
        else:
            reminder.status = ReminderStatus.FAILED
        session.commit()
        return {"reminder_id": reminder_id, "sent": reminder.status == ReminderStatus.SENT}
    except Exception as exc:
        session.rollback()
        raise self.retry(exc=exc)
    finally:
        session.close()


@celery_app.task
def schedule_reminders():
    """Find pending reminders with scheduled_at <= now and enqueue send_reminder."""
    session: Session = get_sync_session()
    try:
        now = datetime.utcnow()
        r = session.execute(
            select(Reminder).where(
                Reminder.scheduled_at <= now,
                Reminder.status == ReminderStatus.PENDING,
            )
        )
        for reminder in r.scalars().all():
            send_reminder.delay(str(reminder.id), str(reminder.tenant_id))
        return {"enqueued": True}
    finally:
        session.close()
