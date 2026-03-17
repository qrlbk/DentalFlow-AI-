"""Add outbox_events table; add status to knowledge_base_items

Revision ID: 20240321000003
Revises: 20240321000002
Create Date: 2024-03-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20240321000003"
down_revision: Union[str, None] = "20240321000002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "outbox_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=True),
        sa.Column("processed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_outbox_events_processed_at", "outbox_events", ["processed_at"], unique=False)

    op.add_column("knowledge_base_items", sa.Column("status", sa.String(20), nullable=False, server_default="published"))


def downgrade() -> None:
    op.drop_column("knowledge_base_items", "status")
    op.drop_index("ix_outbox_events_processed_at", table_name="outbox_events")
    op.drop_table("outbox_events")
