import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Reminder
from app.models.enums import ReminderType, ReminderStatus
from app.schemas.notification import ReminderCreate


async def create_reminder(
    db: AsyncSession, tenant_id: uuid.UUID, data: ReminderCreate
) -> Reminder:
    reminder = Reminder(
        tenant_id=tenant_id,
        appointment_id=data.appointment_id,
        type=ReminderType(data.type),
        scheduled_at=data.scheduled_at,
        status=ReminderStatus.PENDING,
        channel=data.channel,
    )
    db.add(reminder)
    await db.flush()
    return reminder


async def send_notification_whatsapp(to_phone: str, body: str) -> bool:
    # Stub: integrate with WhatsApp API (Twilio/360dialog)
    return True


async def send_notification_email(to_email: str, subject: str, body: str) -> bool:
    # Stub: integrate with SMTP
    return True
