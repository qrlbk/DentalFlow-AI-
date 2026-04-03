import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class DeadLetterJob(Base):
    """
    Durable record of terminal failures for integration processing.

    Used for support/replay and to prevent "silent failure" in integration workflows.
    """

    __tablename__ = "dead_letter_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    integration_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )

    provider: Mapped[str] = mapped_column(sa.String(50), nullable=False)
    job_type: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    queue_name: Mapped[str] = mapped_column(sa.String(100), nullable=False)

    external_event_id: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)

    failure_reason: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    failure_class: Mapped[str | None] = mapped_column(sa.String(200), nullable=True)

    retry_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    first_failed_at: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )
    last_failed_at: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )
    next_replay_allowed_at: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )

    status: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="dead")

    payload_sanitized: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    headers_subset: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    __table_args__ = (
        sa.Index("ix_dead_letter_jobs_tenant_provider", "tenant_id", "provider"),
        sa.Index("ix_dead_letter_jobs_provider_external", "provider", "external_event_id"),
    )

