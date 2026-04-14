import uuid
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.analytics import AnalyticsEvent
from app.models.client import Client
from app.models.scheduling import Appointment
from app.schemas.analytics import DashboardResponse


async def emit_event(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    event_type: str,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    payload: dict | None = None,
) -> None:
    event = AnalyticsEvent(
        tenant_id=tenant_id,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        payload=payload,
    )
    db.add(event)
    await db.flush()


async def get_dashboard(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    branch_id: uuid.UUID | None = None,
) -> DashboardResponse:
    to_date = to_date or datetime.utcnow()
    from_date = from_date or (to_date - timedelta(days=30))

    async def count_event(event_type: str, entity_type_for_branch: str | None = None) -> int:
        q = select(func.count()).select_from(AnalyticsEvent).where(
            AnalyticsEvent.tenant_id == tenant_id,
            AnalyticsEvent.event_type == event_type,
            AnalyticsEvent.created_at >= from_date,
            AnalyticsEvent.created_at <= to_date,
        )
        if branch_id is not None and entity_type_for_branch == "appointment":
            q = q.where(AnalyticsEvent.entity_type == "appointment")
            q = q.join(Appointment, (AnalyticsEvent.entity_id == Appointment.id) & (Appointment.tenant_id == tenant_id))
            q = q.where(Appointment.branch_id == branch_id)
        elif branch_id is not None and entity_type_for_branch == "client":
            q = q.where(AnalyticsEvent.entity_type == "client")
            q = q.join(Client, (AnalyticsEvent.entity_id == Client.id) & (Client.tenant_id == tenant_id))
            q = q.where(Client.preferred_branch_id == branch_id)
        r = await db.execute(q)
        return (r.scalar() or 0) or 0

    total_leads = await count_event("lead_created", "client")
    total_appointments = await count_event("appointment_created", "appointment")
    await count_event("appointment_cancelled", "appointment")
    no_show = await count_event("no_show_marked", "appointment")
    confirmed = await count_event("appointment_confirmed", "appointment")
    completed = await count_event("appointment_completed", "appointment")
    lost = await count_event("lead_lost")

    conversion = (total_appointments / total_leads) if total_leads else 0.0
    confirmation_rate = (confirmed / total_appointments) if total_appointments else 0.0
    no_show_rate = (no_show / total_appointments) if total_appointments else 0.0
    lost_lead_rate = (lost / total_leads) if total_leads else 0.0
    visit_outcome_denom = completed + no_show
    visit_outcome_rate = (
        round(completed / visit_outcome_denom, 4) if visit_outcome_denom else None
    )

    slots_offered = await count_event("slot_offered")
    slots_confirmed = await count_event("booking_confirmed")
    slot_offer_to_confirm = (slots_confirmed / slots_offered) if slots_offered else None
    ai_replies = await count_event("ai_reply_sent")
    escalated = await count_event("conversation_escalated")
    total_handled = (ai_replies or 0) + (escalated or 0)
    ai_containment = (ai_replies / total_handled) if total_handled else None

    return DashboardResponse(
        total_leads=total_leads,
        total_appointments=total_appointments,
        lead_to_appointment_conversion=round(conversion, 4),
        appointment_confirmation_rate=round(confirmation_rate, 4),
        no_show_rate=round(no_show_rate, 4),
        avg_first_response_time_seconds=None,
        lost_lead_rate=round(lost_lead_rate, 4),
        slot_offer_to_confirm_rate=round(slot_offer_to_confirm, 4) if slot_offer_to_confirm is not None else None,
        ai_containment_rate=round(ai_containment, 4) if ai_containment is not None else None,
        appointments_completed=completed,
        appointments_no_show=no_show,
        visit_outcome_rate=visit_outcome_rate,
    )
