"""Add booking_sessions and booking_session_slots tables

Revision ID: 20240317000000
Revises: 20240316000000
Create Date: 2024-03-17

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20240317000000"
down_revision: Union[str, None] = "20240316000000"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "CREATE TYPE bookingsessionstatus AS ENUM "
        "('draft', 'slots_offered', 'slot_selected', 'appointment_created', 'expired', 'cancelled')"
    )
    op.execute("CREATE TYPE bookingofferedby AS ENUM ('ai', 'human')")

    op.create_table(
        "booking_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("client_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scenario_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", postgresql.ENUM("draft", "slots_offered", "slot_selected", "appointment_created", "expired", "cancelled", name="bookingsessionstatus", create_type=False), nullable=False),
        sa.Column("offered_by", postgresql.ENUM("ai", "human", name="bookingofferedby", create_type=False), nullable=False),
        sa.Column("source_message_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("selected_rank", sa.Integer(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["client_id"], ["clients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scenario_id"], ["booking_scenarios.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_message_id"], ["messages.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_booking_sessions_tenant_id", "booking_sessions", ["tenant_id"], unique=False)
    op.create_index("ix_booking_sessions_conversation_id", "booking_sessions", ["conversation_id"], unique=False)
    op.create_index("ix_booking_sessions_status_expires", "booking_sessions", ["status", "expires_at"], unique=False)

    op.create_table(
        "booking_session_slots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("booking_session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("doctor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("service_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("start_at", sa.DateTime(), nullable=False),
        sa.Column("end_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["booking_session_id"], ["booking_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["branch_id"], ["branches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_booking_session_slots_session_id", "booking_session_slots", ["booking_session_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_booking_session_slots_session_id", table_name="booking_session_slots")
    op.drop_table("booking_session_slots")
    op.drop_index("ix_booking_sessions_status_expires", table_name="booking_sessions")
    op.drop_index("ix_booking_sessions_conversation_id", table_name="booking_sessions")
    op.drop_index("ix_booking_sessions_tenant_id", table_name="booking_sessions")
    op.drop_table("booking_sessions")
    op.execute("DROP TYPE IF EXISTS bookingofferedby")
    op.execute("DROP TYPE IF EXISTS bookingsessionstatus")
