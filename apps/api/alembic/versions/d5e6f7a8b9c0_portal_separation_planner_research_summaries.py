"""portal separation, daily assignment planner, research summaries, evidence photos

Revision ID: d5e6f7a8b9c0
Revises: c4d5e6f7a8b9
Create Date: 2026-12-23 02:15:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d5e6f7a8b9c0"
down_revision: str | None = "c4d5e6f7a8b9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Extend responses.text_value from 200 to 2000 characters for multi-line field survey responses
    op.alter_column(
        "responses",
        "text_value",
        existing_type=sa.String(length=200),
        type_=sa.String(length=2000),
        existing_nullable=True,
    )

    # 2. Research summaries table (draft -> in_review -> published -> archived)
    op.create_table(
        "research_summaries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("constituency_id", sa.Uuid(), nullable=True),
        sa.Column("geographic_scope", sa.String(length=200), nullable=False),
        sa.Column("reporting_period", sa.String(length=120), nullable=False),
        sa.Column("findings", sa.Text(), nullable=False),
        sa.Column("methodology", sa.Text(), nullable=False),
        sa.Column("source_references", sa.Text(), nullable=False),
        sa.Column("preparation_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="draft"),
        sa.Column("author_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("submitted_for_review_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('draft', 'in_review', 'published', 'archived')",
            name="ck_research_summaries_status",
        ),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["constituency_id"], ["constituencies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewer_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_research_summaries_author_id", "research_summaries", ["author_id"], unique=False
    )
    op.create_index(
        "ix_research_summaries_constituency_id",
        "research_summaries",
        ["constituency_id"],
        unique=False,
    )
    op.create_index(
        "ix_research_summaries_preparation_date",
        "research_summaries",
        ["preparation_date"],
        unique=False,
    )
    op.create_index("ix_research_summaries_status", "research_summaries", ["status"], unique=False)
    op.create_index(
        "ix_research_summaries_status_date",
        "research_summaries",
        ["status", sa.literal_column("preparation_date DESC")],
        unique=False,
    )

    # 3. Next-day / daily booth assignment planner table
    op.create_table(
        "booth_daily_assignments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("assignment_date", sa.Date(), nullable=False),
        sa.Column("booth_id", sa.Uuid(), nullable=False),
        sa.Column("field_worker_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_by", sa.Uuid(), nullable=False),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("cancelled_by", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="assigned"),
        sa.Column("instruction", sa.String(length=500), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('assigned', 'accepted', 'in_progress', 'completed', 'cancelled')",
            name="ck_booth_daily_assignments_status",
        ),
        sa.ForeignKeyConstraint(["assigned_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["booth_id"], ["booths.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["cancelled_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["field_worker_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_booth_daily_assignments_assignment_date",
        "booth_daily_assignments",
        ["assignment_date"],
        unique=False,
    )
    op.create_index(
        "ix_booth_daily_assignments_booth_id",
        "booth_daily_assignments",
        ["booth_id"],
        unique=False,
    )
    op.create_index(
        "ix_booth_daily_assignments_field_worker_id",
        "booth_daily_assignments",
        ["field_worker_id"],
        unique=False,
    )
    op.create_index(
        "uq_booth_daily_assignments_active",
        "booth_daily_assignments",
        ["assignment_date", "booth_id", "field_worker_id"],
        unique=True,
        postgresql_where=sa.text("status != 'cancelled'"),
    )
    op.create_index(
        "uq_booth_daily_assignments_idempotency",
        "booth_daily_assignments",
        ["assigned_by", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )

    # 4. Optional non-personal issue photo evidence table
    op.create_table(
        "visit_evidence_photos",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("visit_id", sa.Uuid(), nullable=False),
        sa.Column("uploaded_by", sa.Uuid(), nullable=False),
        sa.Column("purpose_acknowledged", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=128), nullable=False),
        sa.Column("mime_type", sa.String(length=64), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("exif_stripped", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["visit_id"], ["visits.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stored_filename"),
    )
    op.create_index(
        "ix_visit_evidence_photos_uploaded_by",
        "visit_evidence_photos",
        ["uploaded_by"],
        unique=False,
    )
    op.create_index(
        "ix_visit_evidence_photos_visit_id",
        "visit_evidence_photos",
        ["visit_id"],
        unique=False,
    )

    # 5. Additive RBAC seed: CANDIDATE role + research_summary permissions (idempotent)
    conn = op.get_bind()
    conn.execute(
        sa.text(
            "INSERT INTO roles (code, description) VALUES ('CANDIDATE', :desc) "
            "ON CONFLICT (code) DO NOTHING"
        ),
        {"desc": "Candidate read-only geospatial and published research view"},
    )
    for p_code, p_desc in [
        (
            "research_summary:manage",
            "Create, edit, and submit research summary drafts for review",
        ),
        ("research_summary:publish", "Approve and publish research summaries"),
        (
            "research_summary:read_published",
            "Read published research summaries within scope",
        ),
    ]:
        conn.execute(
            sa.text(
                "INSERT INTO permissions (code, description) VALUES (:code, :desc) "
                "ON CONFLICT (code) DO NOTHING"
            ),
            {"code": p_code, "desc": p_desc},
        )

    role_perm_pairs = [
        ("ADMIN", "research_summary:manage"),
        ("ADMIN", "research_summary:publish"),
        ("ADMIN", "research_summary:read_published"),
        ("RESEARCHER", "research_summary:manage"),
        ("RESEARCHER", "research_summary:read_published"),
        ("AUDITOR", "research_summary:read_published"),
        ("CANDIDATE", "geography:read"),
        ("CANDIDATE", "research_summary:read_published"),
    ]
    for r_code, p_code in role_perm_pairs:
        conn.execute(
            sa.text(
                "INSERT INTO role_permissions (role_code, permission_code, granted_at) "
                "VALUES (:rc, :pc, NOW()) "
                "ON CONFLICT DO NOTHING"
            ),
            {"rc": r_code, "pc": p_code},
        )


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(
        sa.text(
            "DELETE FROM role_permissions WHERE permission_code IN "
            "('research_summary:manage', 'research_summary:publish', 'research_summary:read_published')"
        )
    )
    conn.execute(sa.text("DELETE FROM role_permissions WHERE role_code = 'CANDIDATE'"))
    conn.execute(
        sa.text(
            "DELETE FROM permissions WHERE code IN "
            "('research_summary:manage', 'research_summary:publish', 'research_summary:read_published')"
        )
    )
    conn.execute(sa.text("DELETE FROM roles WHERE code = 'CANDIDATE'"))

    op.drop_index("ix_visit_evidence_photos_visit_id", table_name="visit_evidence_photos")
    op.drop_index("ix_visit_evidence_photos_uploaded_by", table_name="visit_evidence_photos")
    op.drop_table("visit_evidence_photos")

    op.drop_index("uq_booth_daily_assignments_idempotency", table_name="booth_daily_assignments")
    op.drop_index("uq_booth_daily_assignments_active", table_name="booth_daily_assignments")
    op.drop_index(
        "ix_booth_daily_assignments_field_worker_id", table_name="booth_daily_assignments"
    )
    op.drop_index("ix_booth_daily_assignments_booth_id", table_name="booth_daily_assignments")
    op.drop_index(
        "ix_booth_daily_assignments_assignment_date", table_name="booth_daily_assignments"
    )
    op.drop_table("booth_daily_assignments")

    op.drop_index("ix_research_summaries_status_date", table_name="research_summaries")
    op.drop_index("ix_research_summaries_status", table_name="research_summaries")
    op.drop_index("ix_research_summaries_preparation_date", table_name="research_summaries")
    op.drop_index("ix_research_summaries_constituency_id", table_name="research_summaries")
    op.drop_index("ix_research_summaries_author_id", table_name="research_summaries")
    op.drop_table("research_summaries")

    op.alter_column(
        "responses",
        "text_value",
        existing_type=sa.String(length=2000),
        type_=sa.String(length=200),
        existing_nullable=True,
    )
