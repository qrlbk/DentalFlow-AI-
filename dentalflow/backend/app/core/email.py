"""Shared sync email sending via SMTP (used by auth, workers, etc.)."""
import ssl

from app.core.config import settings

SMTP_TIMEOUT = 30


def send_email_sync(to_email: str, subject: str, body: str) -> bool:
    """Send email via SMTP. Returns True if sent successfully. Always uses STARTTLS and certificate verification."""
    if not settings.smtp_host:
        return False
    try:
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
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
        return True
    except Exception:
        return False
