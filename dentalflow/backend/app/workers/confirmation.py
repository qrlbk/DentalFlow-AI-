"""Send immediate booking/reschedule confirmation after appointment creation or reschedule."""
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.email import send_email_sync
from app.core.database_sync import get_sync_session
from app.models.scheduling import Appointment
from app.models.client import Client
from app.models.tenant import Doctor, Branch, Service
from app.workers.celery_app import celery_app
from app.workers.messaging import send_whatsapp_message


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


def _format_confirmation_body(
    appt, doctor, branch, service, *, is_reschedule: bool = False,
) -> str:
    doctor_name = doctor.full_name if doctor else "Врач"
    branch_name = branch.name if branch else ""
    service_name = service.name if service else ""
    start_str = appt.start_at.strftime("%d.%m.%Y %H:%M") if appt.start_at else ""
    if is_reschedule:
        header = "Ваша запись перенесена.\n\n"
    else:
        header = "Ваша запись подтверждена.\n\n"
    return (
        f"Здравствуйте!\n\n"
        f"{header}"
        f"Услуга: {service_name}\n"
        f"Врач: {doctor_name}\n"
        f"Филиал: {branch_name}\n"
        f"Дата и время: {start_str}\n\n"
        f"Ждём вас!"
    )


def _send_confirmation(client, body: str, tenant_id: str, subject: str) -> bool:
    sent_email = False
    if client and client.email:
        sent_email = send_email_sync(client.email, subject, body)
    if client and client.phone:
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
        body = _format_confirmation_body(appt, doctor, branch, service)
        sent_email = _send_confirmation(client, body, tenant_id, "Подтверждение записи")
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
        body = _format_confirmation_body(appt, doctor, branch, service, is_reschedule=True)
        sent_email = _send_confirmation(client, body, tenant_id, "Перенос записи")
        return {"appointment_id": appointment_id, "sent_email": sent_email}
    finally:
        session.close()
