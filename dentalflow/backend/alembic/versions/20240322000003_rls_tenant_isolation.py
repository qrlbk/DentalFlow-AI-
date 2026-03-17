"""PostgreSQL RLS for tenant isolation on critical tables.

Revision ID: 20240322000003
Revises: 20240322000002
Create Date: 2024-03-22

"""
from typing import Sequence, Union

from alembic import op

revision: str = "20240322000003"
down_revision: Union[str, None] = "20240322000002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("appointments", "conversations", "messages", "clients", "reminders")
POLICY_NAME = "tenant_isolation"
POLICY_USING = "tenant_id = (current_setting('app.current_tenant_id', true))::uuid"


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {POLICY_NAME} ON {table}"
            f" FOR ALL"
            f" USING ({POLICY_USING})"
            f" WITH CHECK ({POLICY_USING})"
        )


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"DROP POLICY IF EXISTS {POLICY_NAME} ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
