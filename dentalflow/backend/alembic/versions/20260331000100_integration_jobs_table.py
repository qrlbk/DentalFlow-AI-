"""Add integration_jobs table for operational reliability.

Revision ID: 20260331000100
Revises: 20240323000000
Create Date: 2026-03-31
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


revision: str = "20260331000100"
down_revision: Union[str, None] = "20240323000000"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "integration_jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=True),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("job_type", sa.String(length=80), nullable=False),
        sa.Column("queue_name", sa.String(length=100), nullable=False),
        sa.Column("external_event_id", sa.String(length=255), nullable=True),
        sa.Column("correlation_id", sa.String(length=80), nullable=True),
        sa.Column(
            "state",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("last_error_class", sa.String(length=200), nullable=True),
        sa.Column("last_error_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payload_sanitized", JSONB(), nullable=True),
        sa.Column("headers_subset", JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "provider",
            "tenant_id",
            "external_event_id",
            name="uq_integration_jobs_dedupe",
        ),
    )

    op.create_index(
        "ix_integration_jobs_tenant_provider_state",
        "integration_jobs",
        ["tenant_id", "provider", "state"],
    )
    op.create_index(
        "ix_integration_jobs_provider_external_event_id",
        "integration_jobs",
        ["provider", "external_event_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_integration_jobs_provider_external_event_id",
        table_name="integration_jobs",
    )
    op.drop_index(
        "ix_integration_jobs_tenant_provider_state",
        table_name="integration_jobs",
    )
    op.drop_table("integration_jobs")

