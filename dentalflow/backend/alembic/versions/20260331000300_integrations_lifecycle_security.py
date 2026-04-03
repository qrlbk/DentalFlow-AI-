"""Integrations lifecycle/security fields and uniqueness.

Revision ID: 20260331000300
Revises: 20260331000200
Create Date: 2026-03-31
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260331000300"
down_revision: Union[str, None] = "20260331000200"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("integrations", sa.Column("last_error", sa.Text(), nullable=True))
    op.add_column("integrations", sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("integrations", sa.Column("last_inbound_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("integrations", sa.Column("last_outbound_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("integrations", sa.Column("webhook_status", sa.String(length=50), nullable=True))
    op.add_column("integrations", sa.Column("webhook_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("integrations", sa.Column("encryption_version", sa.String(length=20), nullable=True))
    op.add_column("integrations", sa.Column("key_id", sa.String(length=50), nullable=True))

    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_integrations_tenant_provider_active
        ON integrations (tenant_id, provider)
        WHERE status IS NULL OR status <> 'disabled'
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_integrations_tenant_provider_active")
    op.drop_column("integrations", "key_id")
    op.drop_column("integrations", "encryption_version")
    op.drop_column("integrations", "webhook_verified_at")
    op.drop_column("integrations", "webhook_status")
    op.drop_column("integrations", "last_outbound_at")
    op.drop_column("integrations", "last_inbound_at")
    op.drop_column("integrations", "last_checked_at")
    op.drop_column("integrations", "last_error")

