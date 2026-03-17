import uuid
from datetime import datetime

from sqlalchemy import Enum as SaEnum, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.enums import ReminderStatus, ReminderType


def _enum_values(e):
    return [x.value for x in e]


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    appointment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("appointments.id", ondelete="CASCADE"),
        nullable=False,
    )
    type: Mapped[ReminderType] = mapped_column(
        SaEnum(ReminderType, values_callable=_enum_values, name="remindertype"),
        nullable=False,
    )
    scheduled_at: Mapped[datetime] = mapped_column(nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(nullable=True)
    status: Mapped[ReminderStatus] = mapped_column(
        SaEnum(ReminderStatus, values_callable=_enum_values, name="reminderstatus"),
        default=ReminderStatus.PENDING,
        nullable=False,
    )
    channel: Mapped[str | None] = mapped_column(String(50), nullable=True)
    retry_count: Mapped[int] = mapped_column(default=0, nullable=False)

    __table_args__ = (Index("ix_reminders_tenant_id", "tenant_id"),)
