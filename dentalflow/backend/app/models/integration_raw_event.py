import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class IntegrationRawEvent(Base):
    __tablename__ = "integration_raw_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    provider: Mapped[str] = mapped_column(sa.String(50), nullable=False)
    external_event_id: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    headers_subset: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    processing_state: Mapped[str] = mapped_column(sa.String(30), nullable=False, default="pending")
    received_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    __table_args__ = (
        sa.Index("ix_integration_raw_events_provider_tenant", "provider", "tenant_id"),
        sa.UniqueConstraint("provider", "tenant_id", "external_event_id", name="uq_integration_raw_events_dedupe"),
    )

