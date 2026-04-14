import uuid
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.analytics import AnalyticsEvent
from app.models.user import User
from app.models.tenant import Tenant
from app.models.audit import AuditLog
from app.core.exceptions import NotFoundError


async def get_user_global(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    r = await db.execute(select(User).where(User.id == user_id).limit(1))
    return r.scalar_one_or_none()


async def list_users_superadmin(
    db: AsyncSession,
    *,
    page: int = 1,
    size: int = 20,
    tenant_id: uuid.UUID | None = None,
    email: str | None = None,
    role: str | None = None,
) -> list[User]:
    q = select(User)
    if tenant_id is not None:
        q = q.where(User.tenant_id == tenant_id)
    if email:
        # Case-insensitive substring match.
        q = q.where(User.email.ilike(f"%{email.strip()}%"))
    if role:
        q = q.where(User.role == role.strip())

    q = q.order_by(User.id.desc()).offset((page - 1) * size).limit(size)
    r = await db.execute(q)
    return list(r.scalars().all())


async def ban_user_global(
    db: AsyncSession, user_id: uuid.UUID, *, ban_until: datetime | None, ban_reason: str
) -> tuple[User, dict, dict]:
    user = await get_user_global(db, user_id)
    if not user:
        raise NotFoundError("User not found")
    old = {"ban_until": user.ban_until, "ban_reason": user.ban_reason}
    user.ban_until = ban_until
    user.ban_reason = ban_reason
    await db.flush()
    new = {"ban_until": user.ban_until, "ban_reason": user.ban_reason}
    return user, old, new


async def unban_user_global(
    db: AsyncSession, user_id: uuid.UUID
) -> tuple[User, dict, dict]:
    user = await get_user_global(db, user_id)
    if not user:
        raise NotFoundError("User not found")
    old = {"ban_until": user.ban_until, "ban_reason": user.ban_reason}
    user.ban_until = None
    user.ban_reason = None
    await db.flush()
    new = {"ban_until": user.ban_until, "ban_reason": user.ban_reason}
    return user, old, new


async def deactivate_user_global(db: AsyncSession, user_id: uuid.UUID) -> tuple[User, dict, dict]:
    user = await get_user_global(db, user_id)
    if not user:
        raise NotFoundError("User not found")
    old = {"is_active": user.is_active}
    user.is_active = False
    await db.flush()
    new = {"is_active": user.is_active}
    return user, old, new


async def list_tenants(db: AsyncSession, page: int = 1, size: int = 20):
    q = select(Tenant).offset((page - 1) * size).limit(size).order_by(Tenant.id)
    r = await db.execute(q)
    return list(r.scalars().all())


async def list_audit_logs(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    entity_type: str | None = None,
    action: str | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    page: int = 1,
    size: int = 50,
) -> list[AuditLog]:
    q = select(AuditLog).where(AuditLog.tenant_id == tenant_id)
    if entity_type:
        q = q.where(AuditLog.entity_type == entity_type)
    if action:
        q = q.where(AuditLog.action == action)
    if from_date:
        q = q.where(AuditLog.created_at >= from_date)
    if to_date:
        q = q.where(AuditLog.created_at <= to_date)
    q = q.order_by(AuditLog.created_at.desc()).offset((page - 1) * size).limit(size)
    r = await db.execute(q)
    return list(r.scalars().all())


async def get_global_analytics_dashboard(
    db: AsyncSession, *, from_date: datetime | None = None, to_date: datetime | None = None
) -> dict:
    # Global aggregation (across all tenants). Branch-level analytics intentionally not included.
    to_date = to_date or datetime.utcnow()
    from_date = from_date or (to_date - timedelta(days=30))

    async def count_event(event_type: str) -> int:
        q = (
            select(func.count())
            .select_from(AnalyticsEvent)
            .where(
                AnalyticsEvent.event_type == event_type,
                AnalyticsEvent.created_at >= from_date,
                AnalyticsEvent.created_at <= to_date,
            )
        )
        r = await db.execute(q)
        return int(r.scalar() or 0)

    total_leads = await count_event("lead_created")
    total_appointments = await count_event("appointment_created")
    no_show = await count_event("no_show_marked")
    confirmed = await count_event("appointment_confirmed")
    completed = await count_event("appointment_completed")
    lost = await count_event("lead_lost")

    slots_offered = await count_event("slot_offered")
    slots_confirmed = await count_event("booking_confirmed")

    ai_replies = await count_event("ai_reply_sent")
    escalated = await count_event("conversation_escalated")

    conversion = (total_appointments / total_leads) if total_leads else 0.0
    confirmation_rate = (confirmed / total_appointments) if total_appointments else 0.0
    no_show_rate = (no_show / total_appointments) if total_appointments else 0.0
    lost_lead_rate = (lost / total_leads) if total_leads else 0.0
    visit_outcome_denom = completed + no_show
    visit_outcome_rate = (
        round(completed / visit_outcome_denom, 4) if visit_outcome_denom else None
    )

    slot_offer_to_confirm = (slots_confirmed / slots_offered) if slots_offered else None
    total_handled = (ai_replies or 0) + (escalated or 0)
    ai_containment = (ai_replies / total_handled) if total_handled else None

    return {
        "total_leads": total_leads,
        "total_appointments": total_appointments,
        "lead_to_appointment_conversion": round(conversion, 4),
        "appointment_confirmation_rate": round(confirmation_rate, 4),
        "no_show_rate": round(no_show_rate, 4),
        "avg_first_response_time_seconds": None,
        "lost_lead_rate": round(lost_lead_rate, 4),
        "slot_offer_to_confirm_rate": round(slot_offer_to_confirm, 4) if slot_offer_to_confirm is not None else None,
        "ai_containment_rate": round(ai_containment, 4) if ai_containment is not None else None,
        "appointments_completed": completed,
        "appointments_no_show": no_show,
        "visit_outcome_rate": visit_outcome_rate,
    }
