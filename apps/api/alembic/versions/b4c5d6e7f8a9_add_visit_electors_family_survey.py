"""add visit_electors and family survey columns

Revision ID: b4c5d6e7f8a9
Revises: a1b2c3d4e5f6
Create Date: 2026-12-27 01:00:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b4c5d6e7f8a9"
down_revision: str | None = "a1b2c3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "visits",
        sa.Column(
            "is_family_survey",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "visits",
        sa.Column("shared_booth_issues_json", sa.Text(), nullable=True),
    )
    op.add_column(
        "visits",
        sa.Column("family_feedback_json", sa.Text(), nullable=True),
    )

    op.create_table(
        "visit_electors",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("visit_id", sa.Uuid(), nullable=False),
        sa.Column("elector_id", sa.Uuid(), nullable=False),
        sa.Column(
            "is_primary",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("family_connection", sa.String(length=64), nullable=True),
        sa.Column(
            "colour_grade",
            sa.String(length=24),
            server_default=sa.text("'not_recorded'"),
            nullable=False,
        ),
        sa.Column("personal_issue", sa.String(length=2000), nullable=True),
        sa.Column("personal_issue_category", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "colour_grade IN ('green', 'yellow', 'red', 'not_recorded')",
            name="ck_visit_electors_colour_grade",
        ),
        sa.ForeignKeyConstraint(["elector_id"], ["booth_electors.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("visit_id", "elector_id", name="uq_visit_electors_visit_elector"),
    )
    op.create_index("ix_visit_electors_visit_id", "visit_electors", ["visit_id"], unique=False)
    op.create_index("ix_visit_electors_elector_id", "visit_electors", ["elector_id"], unique=False)

    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_booth_electors_full_name_lower "
        "ON booth_electors (booth_id, lower(full_name))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_booth_electors_full_name_lower")
    op.drop_index("ix_visit_electors_elector_id", table_name="visit_electors")
    op.drop_index("ix_visit_electors_visit_id", table_name="visit_electors")
    op.drop_table("visit_electors")
    op.drop_column("visits", "family_feedback_json")
    op.drop_column("visits", "shared_booth_issues_json")
    op.drop_column("visits", "is_family_survey")
