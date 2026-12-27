"""add survey_phases, survey_phase_booths, and survey_phase_surveyors

Revision ID: e7f8a9b0c1d2
Revises: d6e7f8a9b0c1
Create Date: 2026-12-27 13:15:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e7f8a9b0c1d2"
down_revision: str | None = "d6e7f8a9b0c1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "survey_phases",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=True),
        sa.Column("constituency_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("planned_start_date", sa.Date(), nullable=True),
        sa.Column("target_completion_date", sa.Date(), nullable=True),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completion_reason", sa.String(length=500), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('draft', 'active', 'paused', 'completed', 'cancelled')",
            name="ck_survey_phases_status",
        ),
        sa.ForeignKeyConstraint(["constituency_id"], ["constituencies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_survey_phases_code", "survey_phases", ["code"], unique=True)
    op.create_index(
        "ix_survey_phases_constituency_id", "survey_phases", ["constituency_id"], unique=False
    )
    op.create_index("ix_survey_phases_status", "survey_phases", ["status"], unique=False)

    op.create_table(
        "survey_phase_booths",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("phase_id", sa.Uuid(), nullable=False),
        sa.Column("booth_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("added_by", sa.Uuid(), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_by", sa.Uuid(), nullable=True),
        sa.Column("completion_reason", sa.String(length=500), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed')",
            name="ck_survey_phase_booths_status",
        ),
        sa.ForeignKeyConstraint(["added_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["booth_id"], ["booths.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["completed_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["phase_id"], ["survey_phases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("phase_id", "booth_id", name="uq_survey_phase_booths_phase_booth"),
    )
    op.create_index(
        "ix_survey_phase_booths_booth_id", "survey_phase_booths", ["booth_id"], unique=False
    )
    op.create_index(
        "ix_survey_phase_booths_phase_id", "survey_phase_booths", ["phase_id"], unique=False
    )

    op.create_table(
        "survey_phase_surveyors",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("phase_id", sa.Uuid(), nullable=False),
        sa.Column("field_worker_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("assigned_by", sa.Uuid(), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("removed_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "status IN ('active', 'removed')",
            name="ck_survey_phase_surveyors_status",
        ),
        sa.ForeignKeyConstraint(["assigned_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["field_worker_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["phase_id"], ["survey_phases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["removed_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "phase_id", "field_worker_id", name="uq_survey_phase_surveyors_phase_worker"
        ),
    )
    op.create_index(
        "ix_survey_phase_surveyors_field_worker_id",
        "survey_phase_surveyors",
        ["field_worker_id"],
        unique=False,
    )
    op.create_index(
        "ix_survey_phase_surveyors_phase_id",
        "survey_phase_surveyors",
        ["phase_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_survey_phase_surveyors_phase_id", table_name="survey_phase_surveyors")
    op.drop_index("ix_survey_phase_surveyors_field_worker_id", table_name="survey_phase_surveyors")
    op.drop_table("survey_phase_surveyors")
    op.drop_index("ix_survey_phase_booths_phase_id", table_name="survey_phase_booths")
    op.drop_index("ix_survey_phase_booths_booth_id", table_name="survey_phase_booths")
    op.drop_table("survey_phase_booths")
    op.drop_index("ix_survey_phases_status", table_name="survey_phases")
    op.drop_index("ix_survey_phases_constituency_id", table_name="survey_phases")
    op.drop_index("ix_survey_phases_code", table_name="survey_phases")
    op.drop_table("survey_phases")
