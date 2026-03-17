from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.email import send_email_sync
from app.core.database_sync import get_sync_session
from app.models.notification import Reminder
from app.models.scheduling import Appointment
from app.models.client import Client
from app.models.enums import ReminderStatus, AppointmentStatus
from app.workers.celery_app import celery_app
from app.workers.beat_lock import beat_lock


@celery_app.task(bind=True, max_retries=2)
def send_reminder(self, reminder_id: str, tenant_id: str):
    """Load reminder, get client email from appointment, send email, update status."""
    session: Session = get_sync_session()
    try:
        r = session.execute(
            select(Reminder).where(
                Reminder.id == UUID(reminder_id),
                Reminder.tenant_id == UUID(tenant_id),
                Reminder.status.in_([ReminderStatus.PENDING, ReminderStatus.PROCESSING]),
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
        if appt.status == AppointmentStatus.CANCELLED:
            reminder.status = ReminderStatus.CANCELLED
            session.commit()
            return {"reminder_id": reminder_id, "sent": False, "reason": "appointment_cancelled"}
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
    """Atomically claim pending reminders (set PROCESSING), then enqueue send_reminder."""
    with beat_lock("schedule_reminders", 55) as acquired:
        if not acquired:
            return {"enqueued": 0}
        session: Session = get_sync_session()
        try:
            now = datetime.utcnow()
            stmt = (
                update(Reminder)
                .where(
                    Reminder.scheduled_at <= now,
                    Reminder.status == ReminderStatus.PENDING,
                )
                .values(status=ReminderStatus.PROCESSING)
                .returning(Reminder.id, Reminder.tenant_id)
            )
            r = session.execute(stmt)
            rows = r.all()
            session.commit()
            for (rid, tid) in rows:
                send_reminder.delay(str(rid), str(tid))
            return {"enqueued": len(rows)}
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
