"""Add missing model fields: client DOB/gender/preferred_time, doctor email/phone/user_id, appointment notes/cancellation_reason, timestamps on tenant entities.

Revision ID: 20240322000001
Revises: 20240322000000
Create Date: 2024-03-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20240322000001"
down_revision: Union[str, None] = "20240322000000"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Clients
    op.add_column("clients", sa.Column("date_of_birth", sa.Date(), nullable=True))
    op.add_column("clients", sa.Column("gender", sa.String(10), nullable=True))
    op.add_column("clients", sa.Column("preferred_time", sa.String(50), nullable=True))

    # Doctors
    op.add_column("doctors", sa.Column("email", sa.String(255), nullable=True))
    op.add_column("doctors", sa.Column("phone", sa.String(50), nullable=True))
    op.add_column("doctors", sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_doctors_user_id", "doctors", "users", ["user_id"], ["id"], ondelete="SET NULL")

    # Appointments
    op.add_column("appointments", sa.Column("notes", sa.Text(), nullable=True))
    op.add_column("appointments", sa.Column("cancellation_reason", sa.Text(), nullable=True))

    # Timestamps on tenant entities (where not already present)
    op.add_column("tenants", sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("tenants", sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("clinics", sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("clinics", sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("branches", sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("branches", sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("doctors", sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("doctors", sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("services", sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("services", sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("working_hours", sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("working_hours", sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("holidays", sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))
    op.add_column("holidays", sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")))


def downgrade() -> None:
    op.drop_column("holidays", "updated_at")
    op.drop_column("holidays", "created_at")
    op.drop_column("working_hours", "updated_at")
    op.drop_column("working_hours", "created_at")
    op.drop_column("services", "updated_at")
    op.drop_column("services", "created_at")
    op.drop_column("doctors", "updated_at")
    op.drop_column("doctors", "created_at")
    op.drop_column("branches", "updated_at")
    op.drop_column("branches", "created_at")
    op.drop_column("clinics", "updated_at")
    op.drop_column("clinics", "created_at")
    op.drop_column("tenants", "updated_at")
    op.drop_column("tenants", "created_at")
    op.drop_column("appointments", "cancellation_reason")
    op.drop_column("appointments", "notes")
    op.drop_constraint("fk_doctors_user_id", "doctors", type_="foreignkey")
    op.drop_column("doctors", "user_id")
    op.drop_column("doctors", "phone")
    op.drop_column("doctors", "email")
    op.drop_column("clients", "preferred_time")
    op.drop_column("clients", "gender")
    op.drop_column("clients", "date_of_birth")
