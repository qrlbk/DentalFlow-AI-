"""Booking session service: create session, get active, create appointment from selected slot."""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.booking_session import BookingSession, BookingSessionSlot
from app.models.enums import BookingSessionStatus, BookingOfferedBy
from app.schemas.scheduling import SlotResponse
from app.core.exceptions import NotFoundError


# Default TTL for offered slots (user must confirm within this time)
BOOKING_SESSION_TTL_MINUTES = 30


async def create_booking_session(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    conversation_id: uuid.UUID,
    client_id: uuid.UUID,
    service_id: uuid.UUID,
    slots: list[SlotResponse],
    source_message_id: uuid.UUID | None = None,
    scenario_id: uuid.UUID | None = None,
    offered_by: BookingOfferedBy = BookingOfferedBy.AI,
) -> BookingSession:
    """Create a new booking session with slots_offered status and given slots. Expires at now + TTL."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    expires_at = now + timedelta(minutes=BOOKING_SESSION_TTL_MINUTES)
    session = BookingSession(
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        client_id=client_id,
        scenario_id=scenario_id,
        status=BookingSessionStatus.SLOTS_OFFERED,
        offered_by=offered_by,
        source_message_id=source_message_id,
        expires_at=expires_at,
    )
    db.add(session)
    await db.flush()
    for rank, slot in enumerate(slots):
        # SlotResponse has start_at, end_at, doctor_id, branch_id; we add service_id
        slot_row = BookingSessionSlot(
            booking_session_id=session.id,
            rank=rank,
            doctor_id=slot.doctor_id,
            branch_id=slot.branch_id,
            service_id=service_id,
            start_at=slot.start_at.replace(tzinfo=None) if slot.start_at.tzinfo else slot.start_at,
            end_at=slot.end_at.replace(tzinfo=None) if slot.end_at.tzinfo else slot.end_at,
        )
        db.add(slot_row)
    await db.flush()
    return session


async def get_active_booking_session(
    db: AsyncSession,
    conversation_id: uuid.UUID,
    tenant_id: uuid.UUID,
) -> BookingSession | None:
    """Return the most recent booking session for this conversation that is slots_offered and not expired."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    r = await db.execute(
        select(BookingSession)
        .where(
            BookingSession.conversation_id == conversation_id,
            BookingSession.tenant_id == tenant_id,
            BookingSession.status == BookingSessionStatus.SLOTS_OFFERED,
            (BookingSession.expires_at.is_(None)) | (BookingSession.expires_at > now),
        )
        .options(selectinload(BookingSession.slots))
        .order_by(BookingSession.created_at.desc())
        .limit(1)
    )
    return r.scalar_one_or_none()


def get_slot_by_rank(session: BookingSession, rank: int) -> BookingSessionSlot | None:
    """Return the slot with the given 0-based rank, or None if out of range."""
    for s in session.slots:
        if s.rank == rank:
            return s
    return None


async def mark_session_appointment_created(
    db: AsyncSession, session: BookingSession
) -> None:
    session.status = BookingSessionStatus.APPOINTMENT_CREATED
    await db.flush()


async def mark_session_expired(db: AsyncSession, session: BookingSession) -> None:
    session.status = BookingSessionStatus.EXPIRED
    await db.flush()
