"""Send immediate booking/reschedule confirmation after appointment creation or reschedule."""
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.email import send_email_sync
from app.core.database_sync import get_sync_session
from app.models.conversation import Conversation
from app.models.scheduling import Appointment
from app.models.client import Client
from app.models.tenant import Doctor, Branch, Service
from app.templates.notification_messages import (
    get_cancellation_body,
    get_confirmation_body,
    get_reschedule_body,
    get_subject,
)
from app.workers.celery_app import celery_app
from app.workers.messaging import send_telegram_message, send_whatsapp_message


def _get_appointment_context(session: Session, appointment_id: str, tenant_id: str):
    """Load appointment and related entities for confirmation message."""
    r = session.execute(
        select(Appointment).where(
            Appointment.id == UUID(appointment_id),
            Appointment.tenant_id == UUID(tenant_id),
        )
    )
    appt = r.scalar_one_or_none()
    if not appt:
        return None, None, None, None, None
    client = session.execute(select(Client).where(Client.id == appt.client_id)).scalar_one_or_none()
    doctor = session.execute(select(Doctor).where(Doctor.id == appt.doctor_id)).scalar_one_or_none()
    branch = session.execute(select(Branch).where(Branch.id == appt.branch_id)).scalar_one_or_none()
    service = session.execute(select(Service).where(Service.id == appt.service_id)).scalar_one_or_none()
    return appt, client, doctor, branch, service


def _resolve_delivery_channel(session: Session, tenant_id: str, client_id: UUID | None, source_channel: str | None) -> str:
    if source_channel:
        src = source_channel.strip().lower()
        if src in {"telegram", "whatsapp"}:
            return src
    if not client_id:
        return ""
    conv = session.execute(
        select(Conversation)
        .where(
            Conversation.tenant_id == UUID(tenant_id),
            Conversation.client_id == client_id,
            Conversation.deleted_at.is_(None),
        )
        .order_by(Conversation.last_message_at.desc().nullslast(), Conversation.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    return (conv.channel or "").strip().lower() if conv else ""


def _send_confirmation(session: Session, client, body: str, tenant_id: str, subject: str) -> bool:
    sent_email = False
    if client and client.email:
        sent_email = send_email_sync(client.email, subject, body)
    if client and client.phone:
        channel = _resolve_delivery_channel(session, tenant_id, client.id if client else None, client.source_channel if client else None)
        if channel == "telegram":
            send_telegram_message.delay(client.phone, body, tenant_id)
        elif channel == "whatsapp":
            send_whatsapp_message.delay(client.phone, body, tenant_id)
        else:
            # Best-effort fallback for mixed channels.
            send_whatsapp_message.delay(client.phone, body, tenant_id)
    return sent_email


@celery_app.task(bind=True, max_retries=2)
def send_booking_confirmation(self, appointment_id: str, tenant_id: str):
    """Send immediate confirmation (email and/or WhatsApp) with appointment details."""
    session: Session = get_sync_session()
    try:
        appt, client, doctor, branch, service = _get_appointment_context(session, appointment_id, tenant_id)
        if not appt:
            return {"appointment_id": appointment_id, "sent": False, "reason": "not_found"}
        lang = client.language if client else None
        body = get_confirmation_body(
            lang,
            service=service.name if service else "",
            doctor=doctor.full_name if doctor else "",
            branch=branch.name if branch else "",
            datetime_str=appt.start_at.strftime("%d.%m.%Y %H:%M") if appt.start_at else "",
        )
        subject = get_subject("confirmation", lang)
        sent_email = _send_confirmation(session, client, body, tenant_id, subject)
        return {"appointment_id": appointment_id, "sent_email": sent_email}
    finally:
        session.close()


@celery_app.task(bind=True, max_retries=2)
def send_reschedule_confirmation(self, appointment_id: str, tenant_id: str):
    """Send reschedule notification (email and/or WhatsApp) with new appointment time."""
    session: Session = get_sync_session()
    try:
        appt, client, doctor, branch, service = _get_appointment_context(session, appointment_id, tenant_id)
        if not appt:
            return {"appointment_id": appointment_id, "sent": False, "reason": "not_found"}
        lang = client.language if client else None
        body = get_reschedule_body(
            lang,
            service=service.name if service else "",
            doctor=doctor.full_name if doctor else "",
            branch=branch.name if branch else "",
            datetime_str=appt.start_at.strftime("%d.%m.%Y %H:%M") if appt.start_at else "",
        )
        subject = get_subject("reschedule", lang)
        sent_email = _send_confirmation(session, client, body, tenant_id, subject)
        return {"appointment_id": appointment_id, "sent_email": sent_email}
    finally:
        session.close()


@celery_app.task(bind=True, max_retries=2)
def send_cancellation_confirmation(self, appointment_id: str, tenant_id: str):
    """Send cancellation notification (email and preferred messenger) with cancelled appointment time."""
    session: Session = get_sync_session()
    try:
        appt, client, doctor, branch, service = _get_appointment_context(session, appointment_id, tenant_id)
        if not appt:
            return {"appointment_id": appointment_id, "sent": False, "reason": "not_found"}
        lang = client.language if client else None
        body = get_cancellation_body(
            lang,
            service=service.name if service else "",
            doctor=doctor.full_name if doctor else "",
            branch=branch.name if branch else "",
            datetime_str=appt.start_at.strftime("%d.%m.%Y %H:%M") if appt.start_at else "",
            reason=(appt.cancellation_reason or "").strip(),
        )
        subject = get_subject("cancellation", lang)
        sent_email = _send_confirmation(session, client, body, tenant_id, subject)
        return {"appointment_id": appointment_id, "sent_email": sent_email}
    finally:
        session.close()
