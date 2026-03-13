import uuid
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.analytics import AnalyticsEvent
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
) -> DashboardResponse:
    to_date = to_date or datetime.utcnow()
    from_date = from_date or (to_date - timedelta(days=30))

    async def count_event(event_type: str) -> int:
        q = select(func.count()).select_from(AnalyticsEvent).where(
            AnalyticsEvent.tenant_id == tenant_id,
            AnalyticsEvent.event_type == event_type,
            AnalyticsEvent.created_at >= from_date,
            AnalyticsEvent.created_at <= to_date,
        )
        r = await db.execute(q)
        return (r.scalar() or 0) or 0

    total_leads = await count_event("lead_created")
    total_appointments = await count_event("appointment_created")
    await count_event("appointment_cancelled")
    no_show = await count_event("no_show_marked")
    confirmed = await count_event("appointment_confirmed")
    lost = await count_event("conversation_lost")

    conversion = (total_appointments / total_leads) if total_leads else 0.0
    confirmation_rate = (confirmed / total_appointments) if total_appointments else 0.0
    no_show_rate = (no_show / total_appointments) if total_appointments else 0.0
    lost_lead_rate = (lost / total_leads) if total_leads else 0.0

    return DashboardResponse(
        total_leads=total_leads,
        total_appointments=total_appointments,
        lead_to_appointment_conversion=round(conversion, 4),
        appointment_confirmation_rate=round(confirmation_rate, 4),
        no_show_rate=round(no_show_rate, 4),
        avg_first_response_time_seconds=None,
        lost_lead_rate=round(lost_lead_rate, 4),
    )
