from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.organisation.models import Constituency, User, utc_now
from mapu_api.modules.research_summaries.models import ResearchSummary
from mapu_api.modules.research_summaries.schemas import (
    PublishedResearchSummaryOut,
    ResearchSummaryCreateRequest,
    ResearchSummaryOut,
    ResearchSummaryUpdateRequest,
)


def _to_out(db: Session, row: ResearchSummary) -> ResearchSummaryOut:
    author = db.get(User, row.author_id)
    reviewer = db.get(User, row.reviewer_id) if row.reviewer_id else None
    out = ResearchSummaryOut.model_validate(row)
    out.author_name = author.display_name if author else None
    out.reviewer_name = reviewer.display_name if reviewer else None
    return out


def create_summary_draft(
    db: Session,
    *,
    payload: ResearchSummaryCreateRequest,
    author_id: UUID,
    authorized_constituency_ids: set[UUID],
    is_admin: bool,
    request_id: str,
) -> ResearchSummaryOut:
    if payload.constituency_id is not None:
        const = db.get(Constituency, payload.constituency_id)
        if const is None:
            raise AppError(404, "CONSTITUENCY_NOT_FOUND", "Constituency not found.")
        if not is_admin and payload.constituency_id not in authorized_constituency_ids:
            raise AppError(403, "SCOPE_DENIED", "Constituency is outside your authorised scope.")

    row = ResearchSummary(
        title=payload.title.strip(),
        constituency_id=payload.constituency_id,
        geographic_scope=payload.geographic_scope.strip(),
        reporting_period=payload.reporting_period.strip(),
        findings=payload.findings.strip(),
        methodology=payload.methodology.strip(),
        source_references=payload.source_references.strip(),
        preparation_date=payload.preparation_date,
        status="draft",
        author_id=author_id,
    )
    db.add(row)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=author_id,
        action="research_summary.created",
        target_type="research_summary",
        target_id=row.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)
    return _to_out(db, row)


def update_summary_draft(
    db: Session,
    *,
    summary_id: UUID,
    payload: ResearchSummaryUpdateRequest,
    actor_id: UUID,
    is_admin: bool,
    request_id: str,
) -> ResearchSummaryOut:
    row = db.get(ResearchSummary, summary_id)
    if row is None:
        raise AppError(404, "SUMMARY_NOT_FOUND", "Research summary not found.")
    if row.status not in ("draft", "in_review"):
        raise AppError(409, "SUMMARY_LOCKED", "Published or archived summaries cannot be edited.")
    if not is_admin and row.author_id != actor_id:
        raise AppError(403, "FORBIDDEN", "Only the author or Company Admin can edit this draft.")

    if payload.title is not None:
        row.title = payload.title.strip()
    if payload.constituency_id is not None:
        if db.get(Constituency, payload.constituency_id) is None:
            raise AppError(404, "CONSTITUENCY_NOT_FOUND", "Constituency not found.")
        row.constituency_id = payload.constituency_id
    if payload.geographic_scope is not None:
        row.geographic_scope = payload.geographic_scope.strip()
    if payload.reporting_period is not None:
        row.reporting_period = payload.reporting_period.strip()
    if payload.findings is not None:
        row.findings = payload.findings.strip()
    if payload.methodology is not None:
        row.methodology = payload.methodology.strip()
    if payload.source_references is not None:
        row.source_references = payload.source_references.strip()
    if payload.preparation_date is not None:
        row.preparation_date = payload.preparation_date

    record_audit_event(
        db,
        actor_user_id=actor_id,
        action="research_summary.updated",
        target_type="research_summary",
        target_id=row.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)
    return _to_out(db, row)


def submit_summary_for_review(
    db: Session,
    *,
    summary_id: UUID,
    actor_id: UUID,
    is_admin: bool,
    request_id: str,
) -> ResearchSummaryOut:
    row = db.get(ResearchSummary, summary_id)
    if row is None:
        raise AppError(404, "SUMMARY_NOT_FOUND", "Research summary not found.")
    if row.status != "draft":
        raise AppError(
            409, "INVALID_TRANSITION", "Only draft summaries can be submitted for review."
        )
    if not is_admin and row.author_id != actor_id:
        raise AppError(403, "FORBIDDEN", "Only the author can submit this draft for review.")

    row.status = "in_review"
    row.submitted_for_review_at = utc_now()
    record_audit_event(
        db,
        actor_user_id=actor_id,
        action="research_summary.submitted_for_review",
        target_type="research_summary",
        target_id=row.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)
    return _to_out(db, row)


def review_and_publish_summary(
    db: Session,
    *,
    summary_id: UUID,
    reviewer_id: UUID,
    decision: str,
    review_notes: str | None,
    request_id: str,
) -> ResearchSummaryOut:
    row = db.get(ResearchSummary, summary_id)
    if row is None:
        raise AppError(404, "SUMMARY_NOT_FOUND", "Research summary not found.")
    if row.status not in ("in_review", "draft"):
        raise AppError(409, "INVALID_TRANSITION", f"Cannot review summary in '{row.status}' state.")

    row.reviewer_id = reviewer_id
    row.review_notes = review_notes.strip() if review_notes else None
    if decision == "approve_publish":
        row.status = "published"
        row.published_at = utc_now()
        action = "research_summary.published"
    else:
        row.status = "draft"
        action = "research_summary.changes_requested"

    record_audit_event(
        db,
        actor_user_id=reviewer_id,
        action=action,
        target_type="research_summary",
        target_id=row.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)
    return _to_out(db, row)


def list_authoring_summaries(
    db: Session,
    *,
    actor_id: UUID,
    is_admin: bool,
    status_filter: str | None = None,
) -> list[ResearchSummaryOut]:
    stmt = select(ResearchSummary).order_by(ResearchSummary.updated_at.desc())
    if not is_admin:
        stmt = stmt.where(ResearchSummary.author_id == actor_id)
    if status_filter:
        stmt = stmt.where(ResearchSummary.status == status_filter)
    rows = list(db.scalars(stmt))
    return [_to_out(db, r) for r in rows]


def list_published_summaries(
    db: Session,
    *,
    authorized_constituency_ids: set[UUID],
    is_admin: bool,
    scope_q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[PublishedResearchSummaryOut]:
    stmt = (
        select(ResearchSummary)
        .where(ResearchSummary.status == "published")
        .order_by(ResearchSummary.preparation_date.desc(), ResearchSummary.published_at.desc())
    )
    if not is_admin and authorized_constituency_ids:
        stmt = stmt.where(
            (ResearchSummary.constituency_id.is_(None))
            | (ResearchSummary.constituency_id.in_(authorized_constituency_ids))
        )
    if scope_q and scope_q.strip():
        stmt = stmt.where(ResearchSummary.geographic_scope.ilike(f"%{scope_q.strip()}%"))
    if date_from is not None:
        stmt = stmt.where(ResearchSummary.preparation_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(ResearchSummary.preparation_date <= date_to)
    rows = list(db.scalars(stmt))
    return [PublishedResearchSummaryOut.model_validate(r) for r in rows]
