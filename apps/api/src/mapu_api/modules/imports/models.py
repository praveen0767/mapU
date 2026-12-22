"""SQLAlchemy model for controlled non-identifying data import batches."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from mapu_api.core.database import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


IMPORT_STATUSES = (
    "UPLOADED",
    "INSPECTING",
    "VALIDATING",
    "VALIDATION_FAILED",
    "READY_FOR_APPROVAL",
    "APPROVED",
    "IMPORTING",
    "COMPLETED",
    "FAILED",
    "ROLLED_BACK",
)

ALLOWED_DATASET_TYPES = ("booth_registry", "elector_summary")


class ImportBatch(Base):
    """Tracks controlled aggregate & registry dataset imports with full provenance."""

    __tablename__ = "import_batches"
    __table_args__ = (
        CheckConstraint(
            "status IN ('UPLOADED','INSPECTING','VALIDATING','VALIDATION_FAILED',"
            "'READY_FOR_APPROVAL','APPROVED','IMPORTING','COMPLETED','FAILED','ROLLED_BACK')",
            name="ck_import_batches_status",
        ),
        CheckConstraint(
            "dataset_type IN ('booth_registry','elector_summary')",
            name="ck_import_batches_dataset_type",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    dataset_type: Mapped[str] = mapped_column(String(48), index=True)
    constituency_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("constituencies.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    source_authority: Mapped[str] = mapped_column(String(200))
    source_revision: Mapped[str] = mapped_column(String(120))
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_sha256: Mapped[str] = mapped_column(String(64), index=True)
    filename: Mapped[str] = mapped_column(String(240))
    status: Mapped[str] = mapped_column(String(32), index=True)
    rows_received: Mapped[int] = mapped_column(Integer, default=0)
    rows_accepted: Mapped[int] = mapped_column(Integer, default=0)
    rows_rejected: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_rows: Mapped[int] = mapped_column(Integer, default=0)
    missing_required: Mapped[int] = mapped_column(Integer, default=0)
    invalid_references: Mapped[int] = mapped_column(Integer, default=0)
    validation_errors_json: Mapped[str] = mapped_column(Text, default="[]")
    staged_payload_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    reconciliation_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    approved_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rolled_back_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
