"""Controlled, idempotent, zero-PII import validation, commit, and reconciliation services."""

import csv
import hashlib
import io
import json
import re
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.imports.models import ImportBatch
from mapu_api.modules.imports.schemas import (
    ImportBatchListOut,
    ImportBatchOut,
    ImportQualitySummaryOut,
    ImportValidateRequest,
)
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    ConstituencyElectorSummary,
)

# Strict personal-identity / political-profiling header prohibition
FORBIDDEN_PII_PATTERN = re.compile(
    r"(epic|voter_?name|elector_?name|father_?name|husband_?name|mother_?name|"
    r"residential_?address|house_?no|phone|mobile|aadhaar|family|caste|religion|"
    r"party_?pref|vote_?intent|persuasion)",
    re.IGNORECASE,
)


def _to_out(b: ImportBatch) -> ImportBatchOut:
    try:
        errs = json.loads(b.validation_errors_json or "[]")
    except json.JSONDecodeError:
        errs = []
    return ImportBatchOut(
        id=b.id,
        dataset_type=b.dataset_type,  # type: ignore[arg-type]
        constituency_id=b.constituency_id,
        source_authority=b.source_authority,
        source_revision=b.source_revision,
        source_url=b.source_url,
        source_sha256=b.source_sha256,
        filename=b.filename,
        status=b.status,  # type: ignore[arg-type]
        rows_received=b.rows_received,
        rows_accepted=b.rows_accepted,
        rows_rejected=b.rows_rejected,
        duplicate_rows=b.duplicate_rows,
        missing_required=b.missing_required,
        invalid_references=b.invalid_references,
        validation_errors=[str(e) for e in errs],
        reconciliation_note=b.reconciliation_note,
        created_by=b.created_by,
        approved_by=b.approved_by,
        created_at=b.created_at,
        completed_at=b.completed_at,
        rolled_back_at=b.rolled_back_at,
    )


def _parse_rows(content: str, file_format: str) -> tuple[list[str], list[dict[str, str]]]:
    if file_format == "json":
        raw = json.loads(content)
        if isinstance(raw, dict):
            raw = [raw]
        if not isinstance(raw, list) or not all(isinstance(r, dict) for r in raw):
            raise ValueError("JSON import must be an object or array of objects.")
        cols: list[str] = []
        rows: list[dict[str, str]] = []
        for item in raw:
            for k in item:
                if str(k) not in cols:
                    cols.append(str(k))
            rows.append({str(k): "" if v is None else str(v).strip() for k, v in item.items()})
        return cols, rows

    reader = csv.DictReader(io.StringIO(content))
    cols = [c.strip() for c in (reader.fieldnames or []) if c]
    rows = [
        {k.strip(): (v.strip() if isinstance(v, str) else "") for k, v in row.items() if k}
        for row in reader
    ]
    return cols, rows


def validate_and_stage_import(
    db: Session,
    *,
    payload: ImportValidateRequest,
    actor_user_id: UUID,
) -> ImportBatchOut:
    """Validate a non-identifying dataset, reject PII immediately, and stage for approval."""
    constituency = db.get(Constituency, payload.constituency_id)
    if constituency is None:
        raise AppError(404, "CONSTITUENCY_NOT_FOUND", "Target constituency not found.")

    sha256 = hashlib.sha256(payload.content.encode("utf-8")).hexdigest()
    errors: list[str] = []

    try:
        columns, rows = _parse_rows(payload.content, payload.file_format)
    except (ValueError, json.JSONDecodeError, csv.Error) as exc:
        batch = ImportBatch(
            dataset_type=payload.dataset_type,
            constituency_id=constituency.id,
            source_authority=payload.source_authority,
            source_revision=payload.source_revision,
            source_url=payload.source_url,
            source_sha256=sha256,
            filename=payload.filename,
            status="VALIDATION_FAILED",
            rows_received=0,
            rows_accepted=0,
            rows_rejected=0,
            validation_errors_json=json.dumps([f"Unable to parse {payload.file_format}: {exc}"]),
            created_by=actor_user_id,
        )
        db.add(batch)
        db.flush()
        return _to_out(batch)

    # Privacy boundary: block any forbidden personal-identity columns without logging row values
    forbidden_cols = [c for c in columns if FORBIDDEN_PII_PATTERN.search(c)]
    if forbidden_cols:
        batch = ImportBatch(
            dataset_type=payload.dataset_type,
            constituency_id=constituency.id,
            source_authority=payload.source_authority,
            source_revision=payload.source_revision,
            source_url=payload.source_url,
            source_sha256=sha256,
            filename=payload.filename,
            status="VALIDATION_FAILED",
            rows_received=len(rows),
            rows_accepted=0,
            rows_rejected=len(rows),
            validation_errors_json=json.dumps(
                [
                    "Privacy boundary violation: forbidden personal-identity column(s) detected: "
                    + ", ".join(forbidden_cols)
                ]
            ),
            staged_payload_json=None,
            created_by=actor_user_id,
        )
        db.add(batch)
        db.flush()
        return _to_out(batch)

    if not rows:
        errors.append("Input file contains zero data rows.")

    accepted_records: list[dict] = []
    duplicate_rows = 0
    missing_required = 0
    invalid_refs = 0

    if payload.dataset_type == "elector_summary":
        seen_keys: set[tuple[int, str]] = set()
        for idx, r in enumerate(rows, 1):
            try:
                roll_year = int(r.get("roll_year", ""))
                roll_type = r.get("roll_type", "").lower()
                male = int(r.get("male_electors", ""))
                female = int(r.get("female_electors", ""))
                third = int(r.get("third_gender_electors", "0") or 0)
                total = int(r.get("total_electors", ""))
            except ValueError:
                missing_required += 1
                errors.append(f"Row {idx}: missing or non-integer elector summary fields.")
                continue
            if roll_type not in ("draft", "final"):
                invalid_refs += 1
                errors.append(f"Row {idx}: roll_type must be 'draft' or 'final'.")
                continue
            if min(male, female, third, total) < 0 or male + female + third != total:
                errors.append(
                    f"Row {idx}: arithmetic mismatch (male + female + third_gender != total)."
                )
                continue
            key = (roll_year, roll_type)
            if key in seen_keys:
                duplicate_rows += 1
                continue
            seen_keys.add(key)
            accepted_records.append(
                {
                    "roll_year": roll_year,
                    "roll_type": roll_type,
                    "publication_date": r.get("publication_date") or payload.source_revision,
                    "male_electors": male,
                    "female_electors": female,
                    "third_gender_electors": third,
                    "total_electors": total,
                    "verification_status": (
                        r.get("verification_status", "provisional")
                        if r.get("verification_status") in ("verified", "provisional", "unverified")
                        else "provisional"
                    ),
                }
            )
    else:  # booth_registry
        seen_codes: set[str] = set()
        for idx, r in enumerate(rows, 1):
            code = r.get("booth_code") or r.get("code") or ""
            name = r.get("polling_station_name") or r.get("display_name") or ""
            if not code or not name:
                missing_required += 1
                errors.append(f"Row {idx}: missing required booth_code or polling_station_name.")
                continue
            if code in seen_codes:
                duplicate_rows += 1
                continue
            seen_codes.add(code)
            accepted_records.append({"code": code[:64], "display_name": name[:200]})

    rejected = len(rows) - len(accepted_records)
    status = "READY_FOR_APPROVAL" if (accepted_records and not errors) else "VALIDATION_FAILED"
    batch = ImportBatch(
        dataset_type=payload.dataset_type,
        constituency_id=constituency.id,
        source_authority=payload.source_authority,
        source_revision=payload.source_revision,
        source_url=payload.source_url,
        source_sha256=sha256,
        filename=payload.filename,
        status=status,
        rows_received=len(rows),
        rows_accepted=len(accepted_records),
        rows_rejected=rejected,
        duplicate_rows=duplicate_rows,
        missing_required=missing_required,
        invalid_references=invalid_refs,
        validation_errors_json=json.dumps(errors[:25]),
        staged_payload_json=json.dumps(accepted_records)
        if status == "READY_FOR_APPROVAL"
        else None,
        reconciliation_note=(
            f"Validated {len(accepted_records)} non-identifying record(s) for {constituency.code}; "
            "awaiting administrator approval."
            if status == "READY_FOR_APPROVAL"
            else "Validation failed; zero records staged."
        ),
        created_by=actor_user_id,
    )
    db.add(batch)
    db.flush()
    return _to_out(batch)


def approve_and_commit_batch(
    db: Session, *, batch_id: UUID, approver_user_id: UUID
) -> ImportBatchOut:
    """Idempotently commit a validated import batch inside the active DB transaction."""
    batch = db.get(ImportBatch, batch_id)
    if batch is None:
        raise AppError(404, "IMPORT_BATCH_NOT_FOUND", "Import batch not found.")
    if batch.status == "COMPLETED":
        return _to_out(batch)
    if batch.status != "READY_FOR_APPROVAL" or not batch.staged_payload_json:
        raise AppError(
            409,
            "IMPORT_INVALID_STATE",
            f"Batch in status '{batch.status}' cannot be committed.",
        )
    if batch.constituency_id is None:
        raise AppError(422, "IMPORT_MISSING_SCOPE", "Batch has no constituency scope.")

    records = json.loads(batch.staged_payload_json)
    created = 0
    unchanged = 0
    now = datetime.now(UTC)
    source_ref = (
        f"{batch.source_url or batch.source_authority} "
        f"({batch.source_revision}, sha256:{batch.source_sha256})"
    )

    if batch.dataset_type == "elector_summary":
        for rec in records:
            existing = db.scalar(
                select(ConstituencyElectorSummary).where(
                    ConstituencyElectorSummary.constituency_id == batch.constituency_id,
                    ConstituencyElectorSummary.roll_year == rec["roll_year"],
                    ConstituencyElectorSummary.roll_type == rec["roll_type"],
                    ConstituencyElectorSummary.source_sha256 == batch.source_sha256,
                )
            )
            if existing is not None:
                unchanged += 1
                continue
            db.add(
                ConstituencyElectorSummary(
                    constituency_id=batch.constituency_id,
                    roll_year=rec["roll_year"],
                    roll_type=rec["roll_type"],
                    publication_date=rec["publication_date"],
                    total_electors=rec["total_electors"],
                    male_electors=rec["male_electors"],
                    female_electors=rec["female_electors"],
                    third_gender_electors=rec["third_gender_electors"],
                    publisher=batch.source_authority,
                    source_url=batch.source_url or "internal://controlled-import",
                    source_sha256=batch.source_sha256,
                    retrieval_date=now,
                    verification_status=rec["verification_status"],
                )
            )
            created += 1
    else:  # booth_registry
        for rec in records:
            existing_b = db.scalar(
                select(Booth).where(
                    Booth.constituency_id == batch.constituency_id,
                    Booth.code == rec["code"],
                )
            )
            if existing_b is not None:
                unchanged += 1
                continue
            db.add(
                Booth(
                    constituency_id=batch.constituency_id,
                    code=rec["code"],
                    display_name=rec["display_name"],
                    status="active",
                    source_reference=source_ref[:500],
                )
            )
            created += 1

    batch.status = "COMPLETED"
    batch.approved_by = approver_user_id
    batch.completed_at = now
    batch.staged_payload_json = None  # drop staged copy after commit
    batch.reconciliation_note = (
        f"Committed transactionally: created={created}, unchanged={unchanged} (idempotent)."
    )
    db.flush()
    return _to_out(batch)


def rollback_batch(db: Session, *, batch_id: UUID, actor_user_id: UUID) -> ImportBatchOut:
    """Mark an un-committed or reconciled batch as ROLLED_BACK with audit note."""
    batch = db.get(ImportBatch, batch_id)
    if batch is None:
        raise AppError(404, "IMPORT_BATCH_NOT_FOUND", "Import batch not found.")
    if batch.status == "ROLLED_BACK":
        return _to_out(batch)
    batch.status = "ROLLED_BACK"
    batch.staged_payload_json = None
    batch.rolled_back_at = datetime.now(UTC)
    batch.reconciliation_note = (
        f"Batch marked ROLLED_BACK by actor {actor_user_id}; staged payload purged."
    )
    db.flush()
    return _to_out(batch)


def list_import_batches(
    db: Session,
    *,
    allowed_constituency_ids: set[UUID] | None,
    constituency_id: UUID | None = None,
    dataset_type: str | None = None,
    status: str | None = None,
    limit: int = 25,
    offset: int = 0,
) -> ImportBatchListOut:
    stmt = select(ImportBatch)
    if allowed_constituency_ids is not None:
        if not allowed_constituency_ids:
            return ImportBatchListOut(items=[], total=0, limit=limit, offset=offset)
        stmt = stmt.where(ImportBatch.constituency_id.in_(allowed_constituency_ids))
    if constituency_id is not None:
        stmt = stmt.where(ImportBatch.constituency_id == constituency_id)
    if dataset_type:
        stmt = stmt.where(ImportBatch.dataset_type == dataset_type)
    if status:
        stmt = stmt.where(ImportBatch.status == status)

    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = list(
        db.scalars(stmt.order_by(ImportBatch.created_at.desc()).offset(offset).limit(limit))
    )
    return ImportBatchListOut(
        items=[_to_out(r) for r in rows], total=total, limit=limit, offset=offset
    )


def get_import_quality_summary(
    db: Session, *, allowed_constituency_ids: set[UUID] | None
) -> ImportQualitySummaryOut:
    stmt = select(ImportBatch)
    if allowed_constituency_ids is not None:
        if not allowed_constituency_ids:
            return ImportQualitySummaryOut(
                total_batches=0,
                completed_batches=0,
                failed_batches=0,
                pending_approval_batches=0,
                rolled_back_batches=0,
            )
        stmt = stmt.where(ImportBatch.constituency_id.in_(allowed_constituency_ids))

    rows = list(db.scalars(stmt.order_by(ImportBatch.created_at.desc())))
    completed = [r for r in rows if r.status == "COMPLETED"]
    failed = [r for r in rows if r.status in ("FAILED", "VALIDATION_FAILED")]
    pending = [r for r in rows if r.status == "READY_FOR_APPROVAL"]
    rolled = [r for r in rows if r.status == "ROLLED_BACK"]
    last_ok = completed[0] if completed else None
    return ImportQualitySummaryOut(
        total_batches=len(rows),
        completed_batches=len(completed),
        failed_batches=len(failed),
        pending_approval_batches=len(pending),
        rolled_back_batches=len(rolled),
        last_completed_at=last_ok.completed_at if last_ok else None,
        last_completed_dataset=last_ok.dataset_type if last_ok else None,
        last_completed_revision=last_ok.source_revision if last_ok else None,
        recent_batches=[_to_out(r) for r in rows[:10]],
    )
