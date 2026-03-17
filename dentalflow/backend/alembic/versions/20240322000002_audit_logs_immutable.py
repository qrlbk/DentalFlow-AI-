"""Audit logs immutability: prevent DELETE on audit_logs.

Revision ID: 20240322000002
Revises: 20240322000001
Create Date: 2024-03-22

"""
from typing import Sequence, Union

from alembic import op

revision: str = "20240322000002"
down_revision: Union[str, None] = "20240322000001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "CREATE OR REPLACE RULE audit_logs_prevent_delete AS ON DELETE TO audit_logs DO INSTEAD NOTHING"
    )


def downgrade() -> None:
    op.execute("DROP RULE IF EXISTS audit_logs_prevent_delete ON audit_logs")
