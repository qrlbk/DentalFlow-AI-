"""Add ban fields to users.

Revision ID: 20260403000100
Revises: 20260331000400
Create Date: 2026-04-03
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260403000100"
down_revision: Union[str, None] = "20260331000400"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("ban_until", sa.DateTime(), nullable=True))
    op.add_column("users", sa.Column("ban_reason", sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "ban_reason")
    op.drop_column("users", "ban_until")

