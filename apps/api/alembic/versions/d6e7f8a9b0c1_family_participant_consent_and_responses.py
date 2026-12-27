"""add participant-level consent on visit_electors and elector_id on responses

Revision ID: d6e7f8a9b0c1
Revises: c5d6e7f8a9b0
Create Date: 2026-12-27 12:30:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d6e7f8a9b0c1"
down_revision: str | None = "c5d6e7f8a9b0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "visit_electors",
        sa.Column(
            "consent_granted",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "visit_electors",
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        "ck_visit_electors_consent_ts",
        "visit_electors",
        "NOT consent_granted OR consented_at IS NOT NULL",
    )

    op.add_column(
        "responses",
        sa.Column("elector_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_responses_elector_id",
        "responses",
        "booth_electors",
        ["elector_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_responses_elector_id", "responses", ["elector_id"], unique=False)
    op.drop_constraint("uq_responses_visit_question", "responses", type_="unique")
    op.create_index(
        "uq_responses_visit_question_household",
        "responses",
        ["visit_id", "question_id"],
        unique=True,
        postgresql_where=sa.text("elector_id IS NULL"),
    )
    op.create_index(
        "uq_responses_visit_question_elector",
        "responses",
        ["visit_id", "question_id", "elector_id"],
        unique=True,
        postgresql_where=sa.text("elector_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_responses_visit_question_elector", table_name="responses")
    op.drop_index("uq_responses_visit_question_household", table_name="responses")
    op.create_unique_constraint(
        "uq_responses_visit_question",
        "responses",
        ["visit_id", "question_id"],
    )
    op.drop_index("ix_responses_elector_id", table_name="responses")
    op.drop_constraint("fk_responses_elector_id", "responses", type_="foreignkey")
    op.drop_column("responses", "elector_id")

    op.drop_constraint("ck_visit_electors_consent_ts", "visit_electors", type_="check")
    op.drop_column("visit_electors", "consented_at")
    op.drop_column("visit_electors", "consent_granted")
