import uuid
from datetime import datetime

from sqlalchemy import Enum as SaEnum, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import BookingSessionStatus, BookingOfferedBy


def _enum_values(e):
    return [x.value for x in e]


class BookingSession(Base):
    """Explicit booking flow state: offered slots, selected rank, expiry. Replaces Conversation.booking_context JSON."""

    __tablename__ = "booking_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clients.id", ondelete="CASCADE"), nullable=False
    )
    scenario_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("booking_scenarios.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[BookingSessionStatus] = mapped_column(
        SaEnum(
            BookingSessionStatus,
            values_callable=_enum_values,
            name="bookingsessionstatus",
        ),
        default=BookingSessionStatus.SLOTS_OFFERED,
        nullable=False,
    )
    offered_by: Mapped[BookingOfferedBy] = mapped_column(
        SaEnum(BookingOfferedBy, values_callable=_enum_values, name="bookingofferedby"),
        default=BookingOfferedBy.AI,
        nullable=False,
    )
    source_message_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("messages.id", ondelete="SET NULL"), nullable=True
    )
    selected_rank: Mapped[int | None] = mapped_column(nullable=True)  # 0-based slot index
    expires_at: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    slots: Mapped[list["BookingSessionSlot"]] = relationship(
        "BookingSessionSlot",
        back_populates="booking_session",
        order_by="BookingSessionSlot.rank",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_booking_sessions_tenant_id", "tenant_id"),
        Index("ix_booking_sessions_conversation_id", "conversation_id"),
        Index("ix_booking_sessions_status_expires", "status", "expires_at"),
    )


class BookingSessionSlot(Base):
    """One offered slot in a booking session; rank is 0-based display order."""

    __tablename__ = "booking_session_slots"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    booking_session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("booking_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    rank: Mapped[int] = mapped_column(nullable=False)
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("branches.id", ondelete="CASCADE"), nullable=False
    )
    service_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False
    )
    start_at: Mapped[datetime] = mapped_column(nullable=False)
    end_at: Mapped[datetime] = mapped_column(nullable=False)

    booking_session: Mapped["BookingSession"] = relationship(
        back_populates="slots"
    )

    __table_args__ = (Index("ix_booking_session_slots_session_id", "booking_session_id"),)
