from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database_sync import get_sync_session
from app.models.automation import Automation, AutomationRun
from app.models.conversation import Conversation
from app.models.client import Client
from app.models.enums import ConversationStatus, AutomationScenarioType
from app.models.analytics import AnalyticsEvent
from app.workers.celery_app import celery_app

FOLLOWUP_DELAY_HOURS = 4
MAX_TOUCHES_DEFAULT = 3


def _send_followup_email(to_email: str, body: str) -> bool:
    if not settings.smtp_host or not to_email:
        return False
    try:
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        msg = MIMEMultipart("alternative")
        msg["Subject"] = "We're here if you need us"
        msg["From"] = settings.smtp_from_email
        msg["To"] = to_email
        msg.attach(MIMEText(body, "plain", "utf-8"))
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            if settings.smtp_user and settings.smtp_password:
                server.starttls()
                server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.smtp_from_email, [to_email], msg.as_string())
        return True
    except Exception:
        return False


@celery_app.task(bind=True, max_retries=2)
def run_followup_automation(self, automation_run_id: str, tenant_id: str):
    """Send follow-up message for this run (email). Update run status."""
    session: Session = get_sync_session()
    try:
        r = session.execute(
            select(AutomationRun).where(
                AutomationRun.id == UUID(automation_run_id),
                AutomationRun.tenant_id == UUID(tenant_id),
            )
        )
        run = r.scalar_one_or_none()
        if not run or run.status != "started":
            return {"run_id": automation_run_id, "status": "skipped"}
        conv = session.execute(
            select(Conversation).where(Conversation.id == run.conversation_id)
        ).scalar_one_or_none()
        if not conv or conv.status != ConversationStatus.WAITING_FOR_CLIENT:
            run.status = "cancelled"
            session.commit()
            return {"run_id": automation_run_id, "status": "cancelled"}
        client = session.execute(select(Client).where(Client.id == conv.client_id)).scalar_one_or_none()
        if not client or not client.email:
            run.status = "cancelled"
            session.commit()
            return {"run_id": automation_run_id, "status": "no_email"}
        body = "Hello! You had a conversation with us recently. Do you have any questions or would you like to book an appointment?"
        if _send_followup_email(client.email, body):
            run.status = "completed"
        else:
            run.status = "failed"
        run.completed_at = datetime.utcnow()
        session.commit()
        return {"run_id": automation_run_id, "status": run.status}
    except Exception as exc:
        session.rollback()
        raise self.retry(exc=exc)
    finally:
        session.close()


@celery_app.task
def schedule_followups():
    """Find conversations waiting_for_client > N hours, apply automation rules, create runs, send follow-ups. Stop if client replied, booked, or max touches."""
    session: Session = get_sync_session()
    try:
        cutoff = datetime.utcnow() - timedelta(hours=FOLLOWUP_DELAY_HOURS)
        r = session.execute(
            select(Conversation).where(
                Conversation.status == ConversationStatus.WAITING_FOR_CLIENT,
                Conversation.last_message_at <= cutoff,
                Conversation.channel == "web_widget",
            )
        )
        conversations = list(r.scalars().all())
        for conv in conversations:
            r_auto = session.execute(
                select(Automation).where(
                    Automation.tenant_id == conv.tenant_id,
                    Automation.scenario_type == AutomationScenarioType.NO_REPLY_AFTER_QUESTION,
                    Automation.is_active == True,
                )
            )
            automations = list(r_auto.scalars().all())
            if not automations:
                continue
            automation = automations[0]
            config = automation.config or {}
            max_touches = config.get("max_touches", MAX_TOUCHES_DEFAULT)
            count_r = session.execute(
                select(func.count()).select_from(AutomationRun).where(
                    AutomationRun.conversation_id == conv.id,
                    AutomationRun.automation_id == automation.id,
                )
            )
            touch_count = (count_r.scalar() or 0) or 0
            if touch_count >= max_touches:
                conv.status = ConversationStatus.LOST
                session.add(
                    AnalyticsEvent(
                        tenant_id=conv.tenant_id,
                        event_type="conversation_lost",
                        entity_type="conversation",
                        entity_id=conv.id,
                        payload={"reason": "max_followup_touches"},
                    )
                )
                session.commit()
                continue
            run = AutomationRun(
                tenant_id=conv.tenant_id,
                automation_id=automation.id,
                conversation_id=conv.id,
                status="started",
                started_at=datetime.utcnow(),
            )
            session.add(run)
            session.commit()
            run_followup_automation.delay(str(run.id), str(conv.tenant_id))
        return {"processed": True}
    finally:
        session.close()
