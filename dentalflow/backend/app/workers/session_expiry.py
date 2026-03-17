"""Expire stale booking sessions (slots_offered past expires_at)."""
from datetime import datetime

from sqlalchemy import update

from app.core.database_sync import get_sync_session
from app.models.booking_session import BookingSession
from app.models.enums import BookingSessionStatus
from app.workers.celery_app import celery_app


@celery_app.task
def expire_stale_booking_sessions():
    """Set status to expired for BookingSessions with status=slots_offered and expires_at < now()."""
    session = get_sync_session()
    try:
        now = datetime.utcnow()
        r = session.execute(
            update(BookingSession)
            .where(
                BookingSession.status == BookingSessionStatus.SLOTS_OFFERED,
                BookingSession.expires_at.isnot(None),
                BookingSession.expires_at < now,
            )
            .values(status=BookingSessionStatus.EXPIRED)
        )
        session.commit()
        return {"expired_count": r.rowcount}
    finally:
        session.close()
