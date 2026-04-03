from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select, func, exists, and_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database_sync import get_sync_session
from app.models.automation import Automation, AutomationRun
from app.models.booking_session import BookingSession
from app.models.conversation import Conversation
from app.models.client import Client
from app.models.scheduling import Appointment
from app.models.enums import (
    ConversationStatus,
    AutomationScenarioType,
    AppointmentStatus,
    BookingSessionStatus,
)
from app.models.analytics import AnalyticsEvent
from app.workers.celery_app import celery_app
from app.workers.beat_lock import beat_lock
from app.templates.followup_messages import get_followup_body

FOLLOWUP_DELAY_HOURS = 4
MAX_TOUCHES_DEFAULT = 3
POST_VISIT_DAYS = 90


def _send_followup_email(to_email: str, body: str) -> bool:
    if not settings.smtp_host or not to_email:
        return False
    try:
        import ssl
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        msg = MIMEMultipart("alternative")
        msg["Subject"] = "We're here if you need us"
        msg["From"] = settings.smtp_from_email
        msg["To"] = to_email
        msg.attach(MIMEText(body, "plain", "utf-8"))
        context = ssl.create_default_context()
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
            server.starttls(context=context)
            if settings.smtp_user and settings.smtp_password:
                server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.smtp_from_email, [to_email], msg.as_string())
        return True
    except Exception:
        return False


@celery_app.task(bind=True, max_retries=2)
def run_followup_automation(self, automation_run_id: str, tenant_id: str):
    """Send follow-up message for this run (email). Update run status. Handles NO_REPLY_AFTER_QUESTION, APPOINTMENT_CANCELLED, SLOTS_OFFERED_NOT_CONFIRMED, NOT_BOOKED."""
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
        auto_r = session.execute(
            select(Automation).where(Automation.id == run.automation_id)
        )
        automation = auto_r.scalar_one_or_none()
        if not automation:
            run.status = "cancelled"
            session.commit()
            return {"run_id": automation_run_id, "status": "cancelled"}
        conv = session.execute(
            select(Conversation).where(Conversation.id == run.conversation_id)
        ).scalar_one_or_none()
        if not conv:
            run.status = "cancelled"
            session.commit()
            return {"run_id": automation_run_id, "status": "cancelled"}
        allowed_statuses = (
            ConversationStatus.WAITING_FOR_CLIENT,
            ConversationStatus.IN_PROGRESS,
        )
        skip_status_check = automation.scenario_type in (
            AutomationScenarioType.APPOINTMENT_CANCELLED,
            AutomationScenarioType.POST_VISIT_NO_REBOOK,
        )
        if not skip_status_check and conv.status not in allowed_statuses:
            run.status = "cancelled"
            session.commit()
            return {"run_id": automation_run_id, "status": "cancelled"}
        client = session.execute(select(Client).where(Client.id == conv.client_id)).scalar_one_or_none()
        if not client or not client.email:
            run.status = "cancelled"
            session.commit()
            return {"run_id": automation_run_id, "status": "no_email"}
        body = get_followup_body(automation.scenario_type, client.language)
        if _send_followup_email(client.email, body):
            run.status = "completed"
            session.add(AnalyticsEvent(
                tenant_id=run.tenant_id,
                event_type="followup_sent",
                entity_type="conversation",
                entity_id=run.conversation_id,
                payload={"scenario": automation.scenario_type.value, "run_id": str(run.id)},
            ))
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


def _process_conversations_for_scenario(
    session: Session,
    conversations: list,
    scenario_type: AutomationScenarioType,
    mark_lost: bool = True,
) -> None:
    """Create runs for given conversations and scenario type. Optionally mark LOST after max_touches.
    Uses SELECT FOR UPDATE on conversation to avoid TOCTOU on touch_count."""
    now = datetime.utcnow()
    for conv in conversations:
        r_auto = session.execute(
            select(Automation).where(
                Automation.tenant_id == conv.tenant_id,
                Automation.scenario_type == scenario_type,
                Automation.is_active == True,
            )
        )
        automations = list(r_auto.scalars().all())
        if not automations:
            continue
        automation = automations[0]
        config = automation.config or {}
        max_touches = config.get("max_touches", MAX_TOUCHES_DEFAULT)
        r_conv = session.execute(
            select(Conversation).where(Conversation.id == conv.id).with_for_update()
        )
        conv_locked = r_conv.scalar_one_or_none()
        if not conv_locked:
            continue
        count_r = session.execute(
            select(func.count()).select_from(AutomationRun).where(
                AutomationRun.conversation_id == conv_locked.id,
                AutomationRun.automation_id == automation.id,
            )
        )
        touch_count = (count_r.scalar() or 0) or 0
        if mark_lost and touch_count >= max_touches:
            conv_locked.status = ConversationStatus.LOST
            session.add(
                AnalyticsEvent(
                    tenant_id=conv_locked.tenant_id,
                    event_type="lead_lost",
                    entity_type="conversation",
                    entity_id=conv_locked.id,
                    payload={"reason": "max_followup_touches", "scenario": scenario_type.value},
                )
            )
            session.commit()
            continue
        run = AutomationRun(
            tenant_id=conv_locked.tenant_id,
            automation_id=automation.id,
            conversation_id=conv_locked.id,
            status="started",
            started_at=now,
        )
        session.add(run)
        session.commit()
        run_followup_automation.delay(str(run.id), str(conv_locked.tenant_id))


@celery_app.task
def schedule_followups():
    """Find conversations waiting_for_client > N hours (NO_REPLY), or NOT_BOOKED / SLOTS_OFFERED_NOT_CONFIRMED; create runs and send follow-ups."""
    with beat_lock("schedule_followups", 290) as acquired:
        if not acquired:
            return {"processed": False}
        session: Session = get_sync_session()
        try:
            now = datetime.utcnow()
            cutoff = now - timedelta(hours=FOLLOWUP_DELAY_HOURS)
            base_filter = and_(
                Conversation.last_message_at <= cutoff,
                Conversation.channel == "web_widget",
            )
            no_upcoming = ~exists().where(
                and_(
                    Appointment.client_id == Conversation.client_id,
                    Appointment.tenant_id == Conversation.tenant_id,
                    Appointment.status.in_([AppointmentStatus.PENDING_CONFIRMATION, AppointmentStatus.CONFIRMED]),
                    Appointment.start_at > now,
                )
            )

            r = session.execute(
                select(Conversation).where(
                    base_filter,
                    Conversation.status == ConversationStatus.WAITING_FOR_CLIENT,
                )
            )
            no_reply_convs = list(r.scalars().all())
            _process_conversations_for_scenario(
                session, no_reply_convs, AutomationScenarioType.NO_REPLY_AFTER_QUESTION
            )

            r = session.execute(
                select(Conversation).where(
                    base_filter,
                    Conversation.status.in_([
                        ConversationStatus.IN_PROGRESS,
                        ConversationStatus.WAITING_FOR_CLIENT,
                    ]),
                    no_upcoming,
                )
            )
            not_booked_convs = list(r.scalars().all())
            _process_conversations_for_scenario(
                session, not_booked_convs, AutomationScenarioType.NOT_BOOKED, mark_lost=True
            )

            slots_offered = and_(
                base_filter,
                Conversation.status.in_([
                    ConversationStatus.IN_PROGRESS,
                    ConversationStatus.WAITING_FOR_CLIENT,
                ]),
                exists(
                    select(1).where(
                        BookingSession.conversation_id == Conversation.id,
                        BookingSession.tenant_id == Conversation.tenant_id,
                        BookingSession.status == BookingSessionStatus.SLOTS_OFFERED,
                        (BookingSession.expires_at.is_(None)) | (BookingSession.expires_at > now),
                    )
                ),
            )
            r = session.execute(select(Conversation).where(slots_offered))
            slots_convs = list(r.scalars().all())
            _process_conversations_for_scenario(
                session, slots_convs, AutomationScenarioType.SLOTS_OFFERED_NOT_CONFIRMED
            )

            return {"processed": True}
        finally:
            session.close()


@celery_app.task
def schedule_post_visit_followups():
    """Find clients with COMPLETED visit N+ days ago and no upcoming appointment; create POST_VISIT_NO_REBOOK runs."""
    with beat_lock("schedule_post_visit_followups", 86000) as acquired:
        if not acquired:
            return {"processed": False, "runs_created": 0}
        session: Session = get_sync_session()
        try:
            now = datetime.utcnow()
            cutoff = now - timedelta(days=POST_VISIT_DAYS)
            r = session.execute(
                select(Appointment.client_id, Appointment.tenant_id)
                .where(
                    Appointment.status == AppointmentStatus.COMPLETED,
                    Appointment.start_at < cutoff,
                )
                .distinct()
            )
            client_tenant_pairs = list(r.all())
            runs_created = 0
            for (client_id, tenant_id) in client_tenant_pairs:
                upcoming = session.execute(
                select(Appointment.id).where(
                    Appointment.client_id == client_id,
                    Appointment.tenant_id == tenant_id,
                    Appointment.start_at > now,
                    Appointment.status != AppointmentStatus.CANCELLED,
                ).limit(1)
                ).first()
                if upcoming:
                    continue
                conv_r = session.execute(
                    select(Conversation)
                    .where(
                        Conversation.client_id == client_id,
                        Conversation.tenant_id == tenant_id,
                    )
                    .order_by(Conversation.last_message_at.desc().nullslast(), Conversation.created_at.desc())
                    .limit(1)
                )
                conv = conv_r.scalar_one_or_none()
                if not conv:
                    continue
                r_auto = session.execute(
                    select(Automation).where(
                        Automation.tenant_id == tenant_id,
                        Automation.scenario_type == AutomationScenarioType.POST_VISIT_NO_REBOOK,
                        Automation.is_active == True,
                    )
                )
                automations = list(r_auto.scalars().all())
                if not automations:
                    continue
                automation = automations[0]
                run = AutomationRun(
                    tenant_id=tenant_id,
                    automation_id=automation.id,
                    conversation_id=conv.id,
                    status="started",
                    started_at=now,
                )
                session.add(run)
                session.commit()
                run_followup_automation.delay(str(run.id), str(tenant_id))
                runs_created += 1
            return {"processed": True, "runs_created": runs_created}
        finally:
            session.close()
