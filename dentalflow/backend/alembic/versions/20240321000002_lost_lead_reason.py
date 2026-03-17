"""Add lost_lead_reason to conversations

Revision ID: 20240321000002
Revises: 20240321000001
Create Date: 2024-03-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20240321000002"
down_revision: Union[str, None] = "20240321000001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("lost_lead_reason", sa.String(50), nullable=True))


def downgrade() -> None:
    op.drop_column("conversations", "lost_lead_reason")
