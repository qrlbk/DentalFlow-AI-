"""Add booking_scenarios and scenario_steps tables

Revision ID: 20240316000000
Revises: 20240315000000
Create Date: 2024-03-16

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20240316000000"
down_revision: Union[str, None] = "20240315000000"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "booking_scenarios",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_booking_scenarios_tenant_id", "booking_scenarios", ["tenant_id"], unique=False)

    op.create_table(
        "scenario_steps",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scenario_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("service_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["scenario_id"], ["booking_scenarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_scenario_steps_scenario_id", "scenario_steps", ["scenario_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_scenario_steps_scenario_id", table_name="scenario_steps")
    op.drop_table("scenario_steps")
    op.drop_index("ix_booking_scenarios_tenant_id", table_name="booking_scenarios")
    op.drop_table("booking_scenarios")
