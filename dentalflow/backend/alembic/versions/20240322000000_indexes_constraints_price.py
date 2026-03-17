"""Indexes, unique constraints, Service.price type, reminderstatus processing

Revision ID: 20240322000000
Revises: 20240321000003
Create Date: 2024-03-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20240322000000"
down_revision: Union[str, None] = "20240321000003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Indexes (IF NOT EXISTS so migration is idempotent)
    op.execute("CREATE INDEX IF NOT EXISTS ix_appointments_doctor_start ON appointments (doctor_id, start_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_appointments_branch_start ON appointments (branch_id, start_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_appointments_client_start ON appointments (client_id, start_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_messages_conversation_id ON messages (conversation_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_conversations_inbox ON conversations (tenant_id, status, last_message_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_conversations_client_id ON conversations (client_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_conversations_assigned ON conversations (assigned_user_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_reminders_schedule ON reminders (status, scheduled_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_reminders_appointment ON reminders (appointment_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_audit_logs_created ON audit_logs (created_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_audit_logs_entity ON audit_logs (entity_type, entity_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_ai_runs_conversation ON ai_runs (conversation_id)")

    # Unique constraints (skip if already exist)
    from alembic import context
    if context.get_context().dialect.name == "postgresql":
        for name, table, cols in [
            ("uq_working_hours_dbd", "working_hours", "doctor_id, branch_id, day_of_week"),
            ("uq_tags_tenant_name", "tags", "tenant_id, name"),
            ("uq_integrations_tenant_provider", "integrations", "tenant_id, provider"),
        ]:
            op.execute(
                "DO $$ BEGIN "
                "ALTER TABLE " + table + " ADD CONSTRAINT " + name + " UNIQUE (" + cols + "); "
                "EXCEPTION WHEN duplicate_object THEN NULL; END $$"
            )

    # Service.price: Float -> Numeric(10, 2)
    op.alter_column(
        "services",
        "price",
        existing_type=sa.Float(),
        type_=sa.Numeric(10, 2),
        existing_nullable=True,
    )

    # Add 'processing' to reminderstatus enum (for atomic reminder scheduling)
    op.execute("ALTER TYPE reminderstatus ADD VALUE IF NOT EXISTS 'processing'")


def downgrade() -> None:
    # Note: PostgreSQL does not support removing an enum value; 'processing' remains
    op.alter_column(
        "services",
        "price",
        existing_type=sa.Numeric(10, 2),
        type_=sa.Float(),
        existing_nullable=True,
    )
    op.drop_constraint("uq_integrations_tenant_provider", "integrations", type_="unique")
    op.drop_constraint("uq_tags_tenant_name", "tags", type_="unique")
    op.drop_constraint("uq_working_hours_dbd", "working_hours", type_="unique")
    op.drop_index("ix_ai_runs_conversation", table_name="ai_runs")
    op.drop_index("ix_audit_logs_entity", table_name="audit_logs")
    op.drop_index("ix_audit_logs_created", table_name="audit_logs")
    op.drop_index("ix_reminders_appointment", table_name="reminders")
    op.drop_index("ix_reminders_schedule", table_name="reminders")
    op.drop_index("ix_conversations_assigned", table_name="conversations")
    op.drop_index("ix_conversations_client_id", table_name="conversations")
    op.drop_index("ix_conversations_inbox", table_name="conversations")
    op.drop_index("ix_messages_conversation_id", table_name="messages")
    op.drop_index("ix_appointments_client_start", table_name="appointments")
    op.drop_index("ix_appointments_branch_start", table_name="appointments")
    op.drop_index("ix_appointments_doctor_start", table_name="appointments")
