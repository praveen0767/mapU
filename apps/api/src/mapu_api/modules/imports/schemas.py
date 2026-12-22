"""Pydantic schemas for controlled data import validation, approval, commit, and history."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

DatasetType = Literal["booth_registry", "elector_summary"]
ImportStatus = Literal[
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
]


class ImportValidateRequest(BaseModel):
    dataset_type: DatasetType
    constituency_id: UUID
    source_authority: str = Field(min_length=2, max_length=200)
    source_revision: str = Field(min_length=2, max_length=120)
    source_url: str | None = Field(default=None, max_length=500)
    filename: str = Field(min_length=1, max_length=240)
    file_format: Literal["csv", "json"] = "csv"
    content: str = Field(min_length=2, max_length=500_000)


class ImportBatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    dataset_type: DatasetType
    constituency_id: UUID | None
    source_authority: str
    source_revision: str
    source_url: str | None
    source_sha256: str
    filename: str
    status: ImportStatus
    rows_received: int
    rows_accepted: int
    rows_rejected: int
    duplicate_rows: int
    missing_required: int
    invalid_references: int
    validation_errors: list[str] = []
    reconciliation_note: str | None = None
    created_by: UUID | None = None
    approved_by: UUID | None = None
    created_at: datetime
    completed_at: datetime | None = None
    rolled_back_at: datetime | None = None


class ImportBatchListOut(BaseModel):
    items: list[ImportBatchOut]
    total: int
    limit: int
    offset: int


class ImportQualitySummaryOut(BaseModel):
    total_batches: int
    completed_batches: int
    failed_batches: int
    pending_approval_batches: int
    rolled_back_batches: int
    last_completed_at: datetime | None = None
    last_completed_dataset: str | None = None
    last_completed_revision: str | None = None
    recent_batches: list[ImportBatchOut] = []
