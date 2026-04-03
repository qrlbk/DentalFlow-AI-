"""Add integration_raw_events table.

Revision ID: 20260331000400
Revises: 20260331000300
Create Date: 2026-03-31
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "20260331000400"
down_revision: Union[str, None] = "20260331000300"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "integration_raw_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=True),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("external_event_id", sa.String(length=255), nullable=True),
        sa.Column("payload", JSONB(), nullable=True),
        sa.Column("headers_subset", JSONB(), nullable=True),
        sa.Column("processing_state", sa.String(length=30), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("provider", "tenant_id", "external_event_id", name="uq_integration_raw_events_dedupe"),
    )
    op.create_index(
        "ix_integration_raw_events_provider_tenant",
        "integration_raw_events",
        ["provider", "tenant_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_integration_raw_events_provider_tenant", table_name="integration_raw_events")
    op.drop_table("integration_raw_events")

