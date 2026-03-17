"""Add exclusion constraint: no overlapping appointments per doctor (non-cancelled)

Revision ID: 20240318000000
Revises: 20240317000000
Create Date: 2024-03-18

"""
from typing import Sequence, Union

from alembic import op

revision: str = "20240318000000"
down_revision: Union[str, None] = "20240317000000"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    # Compare enum to enum so predicate is immutable (no cast to text)
    op.execute("""
        ALTER TABLE appointments
        ADD CONSTRAINT appointments_no_overlap_doctor_time
        EXCLUDE USING gist (
            doctor_id WITH =,
            tsrange(start_at, end_at) WITH &&
        )
        WHERE (status <> 'cancelled'::appointmentstatus)
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE appointments DROP CONSTRAINT IF EXISTS appointments_no_overlap_doctor_time")
