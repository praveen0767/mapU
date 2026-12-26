"""add follow_up_priority, remarks, and response_status to visit_electors

Revision ID: c5d6e7f8a9b0
Revises: b4c5d6e7f8a9
Create Date: 2026-12-27 03:15:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c5d6e7f8a9b0"
down_revision: str | None = "b4c5d6e7f8a9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "visit_electors",
        sa.Column("follow_up_priority", sa.String(length=24), nullable=True),
    )
    op.add_column(
        "visit_electors",
        sa.Column("remarks", sa.String(length=2000), nullable=True),
    )
    op.add_column(
        "visit_electors",
        sa.Column("response_status", sa.String(length=32), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("visit_electors", "response_status")
    op.drop_column("visit_electors", "remarks")
    op.drop_column("visit_electors", "follow_up_priority")
