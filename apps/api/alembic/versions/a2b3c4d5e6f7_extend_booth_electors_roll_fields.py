"""extend booth_electors with electoral roll fields

Revision ID: a2b3c4d5e6f7
Revises: f1a2b3c4d5e6
Create Date: 2026-12-21 16:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a2b3c4d5e6f7"
down_revision: str | None = "f1a2b3c4d5e6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("booth_electors", sa.Column("part_number", sa.Integer(), nullable=True))
    op.add_column(
        "booth_electors", sa.Column("relative_name", sa.String(length=200), nullable=True)
    )
    op.add_column("booth_electors", sa.Column("relative_type", sa.String(length=40), nullable=True))
    op.add_column("booth_electors", sa.Column("house_no", sa.String(length=120), nullable=True))
    op.add_column("booth_electors", sa.Column("section_name", sa.String(length=300), nullable=True))
    op.add_column("booth_electors", sa.Column("age", sa.Integer(), nullable=True))
    op.add_column("booth_electors", sa.Column("gender", sa.String(length=32), nullable=True))
    op.add_column("booth_electors", sa.Column("epic_no", sa.String(length=40), nullable=True))
    op.create_index(
        op.f("ix_booth_electors_part_number"), "booth_electors", ["part_number"], unique=False
    )
    op.create_index(op.f("ix_booth_electors_epic_no"), "booth_electors", ["epic_no"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_booth_electors_epic_no"), table_name="booth_electors")
    op.drop_index(op.f("ix_booth_electors_part_number"), table_name="booth_electors")
    op.drop_column("booth_electors", "epic_no")
    op.drop_column("booth_electors", "gender")
    op.drop_column("booth_electors", "age")
    op.drop_column("booth_electors", "section_name")
    op.drop_column("booth_electors", "house_no")
    op.drop_column("booth_electors", "relative_type")
    op.drop_column("booth_electors", "relative_name")
    op.drop_column("booth_electors", "part_number")
