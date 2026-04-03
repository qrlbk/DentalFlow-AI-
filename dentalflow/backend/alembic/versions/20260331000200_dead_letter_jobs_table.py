"""Add dead_letter_jobs table for terminal failures.

Revision ID: 20260331000200
Revises: 20260331000100
Create Date: 2026-03-31
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


revision: str = "20260331000200"
down_revision: Union[str, None] = "20260331000100"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "dead_letter_jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("integration_job_id", UUID(as_uuid=True), nullable=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=True),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("job_type", sa.String(length=80), nullable=False),
        sa.Column("queue_name", sa.String(length=100), nullable=False),
        sa.Column("external_event_id", sa.String(length=255), nullable=True),
        sa.Column("correlation_id", sa.String(length=80), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("failure_class", sa.String(length=200), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("first_failed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_failed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_replay_allowed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default=sa.text("'dead'")),
        sa.Column("payload_sanitized", JSONB(), nullable=True),
        sa.Column("headers_subset", JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_index(
        "ix_dead_letter_jobs_tenant_provider",
        "dead_letter_jobs",
        ["tenant_id", "provider"],
    )
    op.create_index(
        "ix_dead_letter_jobs_provider_external",
        "dead_letter_jobs",
        ["provider", "external_event_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_dead_letter_jobs_provider_external",
        table_name="dead_letter_jobs",
    )
    op.drop_index(
        "ix_dead_letter_jobs_tenant_provider",
        table_name="dead_letter_jobs",
    )
    op.drop_table("dead_letter_jobs")

