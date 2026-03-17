"""Add soft delete (deleted_at) and merged_into_client_id for audit

Revision ID: 20240320000000
Revises: 20240319000000
Create Date: 2024-03-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20240320000000"
down_revision: Union[str, None] = "20240319000000"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("clients", sa.Column("deleted_at", sa.DateTime(), nullable=True))
    op.add_column("clients", sa.Column("merged_into_client_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_clients_merged_into_client_id",
        "clients", "clients",
        ["merged_into_client_id"], ["id"],
        ondelete="SET NULL",
    )
    op.add_column("appointments", sa.Column("deleted_at", sa.DateTime(), nullable=True))
    op.add_column("conversations", sa.Column("deleted_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("conversations", "deleted_at")
    op.drop_column("appointments", "deleted_at")
    op.drop_constraint("fk_clients_merged_into_client_id", "clients", type_="foreignkey")
    op.drop_column("clients", "merged_into_client_id")
    op.drop_column("clients", "deleted_at")
