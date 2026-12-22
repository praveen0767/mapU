"""add cadre_members table for party cadre directory

Revision ID: b3c4d5e6f7a8
Revises: a2b3c4d5e6f7
Create Date: 2026-12-21 17:20:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b3c4d5e6f7a8"
down_revision: str | None = "a2b3c4d5e6f7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "cadre_members",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("constituency_id", sa.Uuid(), nullable=False),
        sa.Column("booth_id", sa.Uuid(), nullable=False),
        sa.Column("booth_number", sa.Integer(), nullable=False),
        sa.Column("serial_number", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("village", sa.String(length=160), nullable=False),
        sa.Column("phone_number", sa.String(length=32), nullable=False),
        sa.Column("source_reference", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["booth_id"], ["booths.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["constituency_id"], ["constituencies.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "booth_id", "full_name", "phone_number", name="uq_cadre_members_booth_name_phone"
        ),
    )
    op.create_index(op.f("ix_cadre_members_booth_id"), "cadre_members", ["booth_id"], unique=False)
    op.create_index(
        op.f("ix_cadre_members_constituency_id"),
        "cadre_members",
        ["constituency_id"],
        unique=False,
    )
    op.create_index(op.f("ix_cadre_members_village"), "cadre_members", ["village"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_cadre_members_village"), table_name="cadre_members")
    op.drop_index(op.f("ix_cadre_members_constituency_id"), table_name="cadre_members")
    op.drop_index(op.f("ix_cadre_members_booth_id"), table_name="cadre_members")
    op.drop_table("cadre_members")
