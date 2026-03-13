"""Add booking_context to conversations for confirm-first widget flow

Revision ID: 20240315000000
Revises: 20240314000000
Create Date: 2024-03-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20240315000000"
down_revision: Union[str, None] = "20240314000000"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "conversations",
        sa.Column("booking_context", postgresql.JSONB(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("conversations", "booking_context")
