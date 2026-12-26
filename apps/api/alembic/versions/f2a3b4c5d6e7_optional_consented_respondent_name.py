"""Store an optional, separately consented respondent name on each visit.

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
Create Date: 2026-12-24
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID

import sqlalchemy as sa

from alembic import op

revision: str = "f2a3b4c5d6e7"
down_revision: str | None = "e1f2a3b4c5d6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("visits", sa.Column("respondent_name", sa.String(length=200), nullable=True))
    op.add_column(
        "visits", sa.Column("respondent_name_consent_at", sa.DateTime(timezone=True), nullable=True)
    )

    notice_text = (
        "This voluntary community research survey collects structured feedback on local public "
        "services and community priorities. Participation is voluntary; you may decline or stop "
        "at any time without consequence. A respondent name is optional and is recorded only if "
        "you separately agree to the name-recording choice in the survey. Leaving it blank does "
        "not affect participation. No phone number or identity document is requested in the survey."
    )
    consent_table = sa.table(
        "consent_versions",
        sa.column("id", sa.Uuid()),
        sa.column("version", sa.String()),
        sa.column("locale", sa.String()),
        sa.column("title", sa.String()),
        sa.column("notice_text", sa.Text()),
        sa.column("content_hash", sa.String()),
        sa.column("is_active", sa.Boolean()),
        sa.column("approved_at", sa.DateTime(timezone=True)),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    now = datetime.now(UTC)
    op.bulk_insert(
        consent_table,
        [
            {
                "id": UUID("00000000-0000-4000-8000-000000000002"),
                "version": "v2-optional-respondent-name",
                "locale": "en",
                "title": "Voluntary Community Research Consent Notice",
                "notice_text": notice_text,
                "content_hash": sha256(notice_text.encode("utf-8")).hexdigest(),
                "is_active": True,
                "approved_at": now,
                "created_at": now,
            }
        ],
    )


def downgrade() -> None:
    connection = op.get_bind()
    respondent_data_exists = connection.scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM visits WHERE respondent_name IS NOT NULL "
            "OR respondent_name_consent_at IS NOT NULL)"
        )
    )
    consent_version_is_referenced = connection.scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM visits WHERE consent_version_id = "
            "'00000000-0000-4000-8000-000000000002'::uuid) OR EXISTS "
            "(SELECT 1 FROM consent_dispositions WHERE consent_version_id = "
            "'00000000-0000-4000-8000-000000000002'::uuid)"
        )
    )
    if respondent_data_exists or consent_version_is_referenced:
        raise RuntimeError(
            "Cannot downgrade respondent-name consent migration while respondent data or "
            "consent-version references exist. Preserve/export them before rollback."
        )
    op.execute(
        sa.text("DELETE FROM consent_versions WHERE version = 'v2-optional-respondent-name'")
    )
    op.drop_column("visits", "respondent_name_consent_at")
    op.drop_column("visits", "respondent_name")
