"""Add service_doctor_branches table

Revision ID: 20240314000000
Revises: 20240313000000
Create Date: 2024-03-14

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20240314000000"
down_revision: Union[str, None] = "20240313000000"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "service_doctor_branches",
        sa.Column("service_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("doctor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["branch_id"], ["branches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("service_id", "doctor_id", "branch_id"),
    )
    op.create_index(
        "ix_service_doctor_branches_service_id",
        "service_doctor_branches",
        ["service_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_service_doctor_branches_service_id",
        table_name="service_doctor_branches",
    )
    op.drop_table("service_doctor_branches")
