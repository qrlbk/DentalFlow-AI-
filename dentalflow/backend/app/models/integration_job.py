import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class IntegrationJob(Base):
    """
    Durable operational state for integration processing.

    This is the foundation for reliability:
    - HTTP/webhook handlers enqueue jobs (thin endpoints)
    - workers transition state and, on terminal failures, emit DLQ records.
    """

    __tablename__ = "integration_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )

    provider: Mapped[str] = mapped_column(sa.String(50), nullable=False)
    job_type: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    queue_name: Mapped[str] = mapped_column(sa.String(100), nullable=False)

    external_event_id: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)

    # pending | processing | done | failed | dead_lettered
    state: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="pending")
    attempts: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)

    next_retry_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    last_error_class: Mapped[str | None] = mapped_column(sa.String(200), nullable=True)
    last_error_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    last_heartbeat_at: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )

    payload_sanitized: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    headers_subset: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    __table_args__ = (
        sa.Index("ix_integration_jobs_tenant_provider_state", "tenant_id", "provider", "state"),
        sa.Index("ix_integration_jobs_provider_external_event_id", "provider", "external_event_id"),
        sa.UniqueConstraint("provider", "tenant_id", "external_event_id", name="uq_integration_jobs_dedupe"),
    )

