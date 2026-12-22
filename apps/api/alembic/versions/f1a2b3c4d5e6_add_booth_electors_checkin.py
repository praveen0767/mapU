"""add booth_electors and assignment elector_id for person-linked check-in

Revision ID: f1a2b3c4d5e6
Revises: e01744a95b71
Create Date: 2026-12-21 16:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f1a2b3c4d5e6"
down_revision: str | None = "e01744a95b71"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "booth_electors",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("booth_id", sa.Uuid(), nullable=False),
        sa.Column("serial_number", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("address", sa.String(length=400), nullable=False),
        sa.Column("availability_status", sa.String(length=32), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("source_reference", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "availability_status IN ('available', 'not_available')",
            name="ck_booth_electors_availability",
        ),
        sa.ForeignKeyConstraint(["booth_id"], ["booths.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("booth_id", "serial_number", name="uq_booth_electors_booth_serial"),
    )
    op.create_index(
        op.f("ix_booth_electors_booth_id"), "booth_electors", ["booth_id"], unique=False
    )
    op.create_index(
        "ix_booth_electors_booth_name", "booth_electors", ["booth_id", "full_name"], unique=False
    )

    op.add_column("assignments", sa.Column("elector_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_assignments_elector_id"), "assignments", ["elector_id"], unique=False)
    op.create_foreign_key(
        "fk_assignments_elector_id",
        "assignments",
        "booth_electors",
        ["elector_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint("fk_assignments_elector_id", "assignments", type_="foreignkey")
    op.drop_index(op.f("ix_assignments_elector_id"), table_name="assignments")
    op.drop_column("assignments", "elector_id")
    op.drop_index("ix_booth_electors_booth_name", table_name="booth_electors")
    op.drop_index(op.f("ix_booth_electors_booth_id"), table_name="booth_electors")
    op.drop_table("booth_electors")
