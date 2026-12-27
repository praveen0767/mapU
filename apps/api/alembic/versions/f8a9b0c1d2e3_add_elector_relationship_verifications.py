"""Add elector_relationship_verifications table for explicit family mapping verification.

Revision ID: f8a9b0c1d2e3
Revises: e7f8a9b0c1d2
Create Date: 2026-12-27
"""

import sqlalchemy as sa

from alembic import op

revision = "f8a9b0c1d2e3"
down_revision = "e7f8a9b0c1d2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "elector_relationship_verifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("person_a_elector_id", sa.Uuid(), nullable=False),
        sa.Column("person_b_elector_id", sa.Uuid(), nullable=False),
        sa.Column("proposed_relationship", sa.String(length=40), nullable=False),
        sa.Column("confirmed_relationship", sa.String(length=40), nullable=True),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("evidence_category", sa.String(length=40), nullable=False),
        sa.Column("evidence_source", sa.String(length=120), nullable=False),
        sa.Column(
            "verification_method",
            sa.String(length=40),
            server_default=sa.text("'surveyor_manual'"),
            nullable=False,
        ),
        sa.Column("verified_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("audit_notes", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "person_a_elector_id <> person_b_elector_id",
            name="ck_rel_verif_not_self",
        ),
        sa.CheckConstraint(
            "verification_status IN ('confirmed', 'corrected', 'dismissed', 'revoked')",
            name="ck_rel_verif_status",
        ),
        sa.CheckConstraint(
            "confirmed_relationship IS NULL OR confirmed_relationship IN ("
            "'father', 'mother', 'husband', 'wife', 'son', 'daughter', "
            "'brother', 'sister', 'other_relative', 'unrelated_household_member', 'not_sure'"
            ")",
            name="ck_rel_verif_confirmed_type",
        ),
        sa.CheckConstraint(
            "evidence_category IN ("
            "'STRONG_SOURCE_MATCH', 'SUPPORTED_HOUSEHOLD_MATCH', "
            "'POSSIBLE_MATCH', 'UNVERIFIED_HOUSEHOLD_MEMBER'"
            ")",
            name="ck_rel_verif_evidence_category",
        ),
        sa.ForeignKeyConstraint(
            ["person_a_elector_id"], ["booth_electors.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["person_b_elector_id"], ["booth_electors.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["revoked_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["verified_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "person_a_elector_id",
            "person_b_elector_id",
            name="uq_rel_verif_pair",
        ),
    )
    op.create_index(
        op.f("ix_elector_relationship_verifications_person_a_elector_id"),
        "elector_relationship_verifications",
        ["person_a_elector_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_elector_relationship_verifications_person_b_elector_id"),
        "elector_relationship_verifications",
        ["person_b_elector_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_elector_relationship_verifications_verification_status"),
        "elector_relationship_verifications",
        ["verification_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_elector_relationship_verifications_verified_by_user_id"),
        "elector_relationship_verifications",
        ["verified_by_user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_elector_relationship_verifications_verified_by_user_id"),
        table_name="elector_relationship_verifications",
    )
    op.drop_index(
        op.f("ix_elector_relationship_verifications_verification_status"),
        table_name="elector_relationship_verifications",
    )
    op.drop_index(
        op.f("ix_elector_relationship_verifications_person_b_elector_id"),
        table_name="elector_relationship_verifications",
    )
    op.drop_index(
        op.f("ix_elector_relationship_verifications_person_a_elector_id"),
        table_name="elector_relationship_verifications",
    )
    op.drop_table("elector_relationship_verifications")
