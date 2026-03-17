import ssl
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from app.core.config import settings
from app.workers.celery_app import celery_app

SMTP_TIMEOUT = 30


@celery_app.task(bind=True, max_retries=3)
def send_whatsapp_message(self, to_phone: str, body: str, tenant_id: str):
    # Stub: call WhatsApp API (Twilio / 360dialog)
    try:
        return {"status": "sent", "to": to_phone}
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(bind=True, max_retries=3)
def send_email_message(self, to_email: str, subject: str, body: str, tenant_id: str):
    """Send email via SMTP from settings."""
    if not settings.smtp_host:
        return {"status": "skipped", "to": to_email, "reason": "SMTP not configured"}
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from_email
        msg["To"] = to_email
        msg.attach(MIMEText(body, "plain", "utf-8"))
        context = ssl.create_default_context()
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=SMTP_TIMEOUT) as server:
            server.starttls(context=context)
            if settings.smtp_user and settings.smtp_password:
                server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.smtp_from_email, [to_email], msg.as_string())
        return {"status": "sent", "to": to_email}
    except Exception as exc:
        raise self.retry(exc=exc)
