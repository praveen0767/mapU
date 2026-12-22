import re
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.access_control.policy import ROLE_FIELD_WORKER
from mapu_api.modules.assignments.formatting import format_short_booth_address
from mapu_api.modules.assignments.models import Assignment, BoothDailyAssignment
from mapu_api.modules.assignments.planner_schemas import (
    DailyAssignmentCreateRequest,
    DailyAssignmentOut,
    DailyAssignmentUpdateRequest,
    DailyPlannerViewOut,
    UnassignedBoothOut,
    UnassignedSurveyorOut,
)
from mapu_api.modules.assignments.service import start_anonymous_booth_interview
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    User,
    UserRole,
    utc_now,
)

IST = ZoneInfo("Asia/Kolkata")
_PHONE_OR_EPIC_RE = re.compile(r"(\+?\d[\d\s-]{8,}\d|[A-Z]{3}\d{7})")


def tomorrow_ist() -> date:
    return (datetime.now(IST) + timedelta(days=1)).date()


def _validate_no_pii_instruction(text: str | None) -> str | None:
    if text is None:
        return None
    cleaned = text.strip()
    if not cleaned:
        return None
    if _PHONE_OR_EPIC_RE.search(cleaned):
        raise AppError(
            422,
            "INSTRUCTION_PII_FORBIDDEN",
            "Operational instructions must not contain phone numbers or EPIC voter identifiers.",
        )
    return cleaned


def _validate_active_surveyor(db: Session, field_worker_id: UUID) -> User:
    worker = db.get(User, field_worker_id)
    if worker is None or worker.status != "active":
        raise AppError(
            422,
            "INVALID_SURVEYOR",
            "Assigned surveyor account does not exist or is not active.",
        )
    has_role = db.scalar(
        select(UserRole).where(
            UserRole.user_id == worker.id, UserRole.role_code == ROLE_FIELD_WORKER
        )
    )
    if has_role is None:
        raise AppError(
            422,
            "INVALID_SURVEYOR_ROLE",
            "Selected user does not hold the FIELD_WORKER surveyor role.",
        )
    return worker


def _to_daily_out(db: Session, row: BoothDailyAssignment) -> DailyAssignmentOut:
    booth = db.get(Booth, row.booth_id)
    const = db.get(Constituency, booth.constituency_id) if booth else None
    worker = db.get(User, row.field_worker_id)
    assigner = db.get(User, row.assigned_by)
    return DailyAssignmentOut(
        id=row.id,
        assignment_date=row.assignment_date,
        booth_id=row.booth_id,
        booth_code=booth.code if booth else "",
        booth_short=format_short_booth_address(booth.code, booth.display_name) if booth else "N/A",
        booth_name=booth.display_name if booth else "",
        constituency_code=const.code if const else "",
        field_worker_id=row.field_worker_id,
        field_worker_name=worker.display_name if worker else "",
        field_worker_email=(worker.email or worker.username or worker.display_name)
        if worker
        else "",
        assigned_by=row.assigned_by,
        assigned_by_name=assigner.display_name if assigner else None,
        status=row.status,  # type: ignore[arg-type]
        instruction=row.instruction,
        cancelled_at=row.cancelled_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def get_daily_planner_view(
    db: Session,
    *,
    target_date: date | None,
    authorized_booth_ids: set[UUID],
    is_admin: bool,
) -> DailyPlannerViewOut:
    resolved_date = target_date or tomorrow_ist()

    stmt = (
        select(BoothDailyAssignment)
        .where(BoothDailyAssignment.assignment_date == resolved_date)
        .order_by(BoothDailyAssignment.created_at.desc())
    )
    if not is_admin:
        stmt = stmt.where(BoothDailyAssignment.booth_id.in_(authorized_booth_ids))
    rows = list(db.scalars(stmt))

    booth_stmt = select(Booth).where(Booth.status == "active").order_by(Booth.code)
    if not is_admin:
        booth_stmt = booth_stmt.where(Booth.id.in_(authorized_booth_ids))
    all_booths = list(db.scalars(booth_stmt))
    const_map = {c.id: c.code for c in db.scalars(select(Constituency))}

    worker_stmt = (
        select(User)
        .join(UserRole, UserRole.user_id == User.id)
        .where(User.status == "active", UserRole.role_code == ROLE_FIELD_WORKER)
        .order_by(User.display_name)
    )
    all_workers = list(db.scalars(worker_stmt))

    active_booth_ids = {r.booth_id for r in rows if r.status != "cancelled"}
    active_worker_ids = {r.field_worker_id for r in rows if r.status != "cancelled"}

    unassigned_booths = [
        UnassignedBoothOut(
            id=b.id,
            code=b.code,
            booth_short=format_short_booth_address(b.code, b.display_name),
            display_name=b.display_name,
            constituency_code=const_map.get(b.constituency_id, ""),
        )
        for b in all_booths
        if b.id not in active_booth_ids
    ]
    unassigned_surveyors = [
        UnassignedSurveyorOut(
            id=w.id,
            display_name=w.display_name,
            email=w.email or w.username or w.display_name,
        )
        for w in all_workers
        if w.id not in active_worker_ids
    ]

    return DailyPlannerViewOut(
        assignment_date=resolved_date,
        default_tomorrow_ist=tomorrow_ist(),
        assignments=[_to_daily_out(db, r) for r in rows],
        unassigned_booths=unassigned_booths,
        unassigned_surveyors=unassigned_surveyors,
        all_booths_count=len(all_booths),
        all_surveyors_count=len(all_workers),
    )


def create_daily_assignment(
    db: Session,
    *,
    payload: DailyAssignmentCreateRequest,
    actor_user_id: UUID,
    idempotency_key: str | None,
    request_id: str,
) -> DailyAssignmentOut:
    target_date = payload.assignment_date or tomorrow_ist()
    if idempotency_key:
        existing_idem = db.scalar(
            select(BoothDailyAssignment).where(
                BoothDailyAssignment.assigned_by == actor_user_id,
                BoothDailyAssignment.idempotency_key == idempotency_key,
            )
        )
        if existing_idem is not None:
            return _to_daily_out(db, existing_idem)

    booth = db.get(Booth, payload.booth_id)
    if booth is None or booth.status != "active":
        raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found or inactive.")

    _validate_active_surveyor(db, payload.field_worker_id)
    if payload.field_worker_id == actor_user_id:
        raise AppError(
            403,
            "SELF_ASSIGNMENT_FORBIDDEN",
            "Surveyors cannot assign booths to themselves.",
        )

    cleaned_instruction = _validate_no_pii_instruction(payload.instruction)

    duplicate = db.scalar(
        select(BoothDailyAssignment).where(
            BoothDailyAssignment.assignment_date == target_date,
            BoothDailyAssignment.booth_id == booth.id,
            BoothDailyAssignment.field_worker_id == payload.field_worker_id,
            BoothDailyAssignment.status != "cancelled",
        )
    )
    if duplicate is not None:
        raise AppError(
            409,
            "DUPLICATE_DAILY_ASSIGNMENT",
            "This booth is already assigned to this surveyor for the selected date.",
        )

    row = BoothDailyAssignment(
        assignment_date=target_date,
        booth_id=booth.id,
        field_worker_id=payload.field_worker_id,
        assigned_by=actor_user_id,
        status="assigned",
        instruction=cleaned_instruction,
        idempotency_key=idempotency_key,
    )
    db.add(row)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise AppError(
            409,
            "DUPLICATE_DAILY_ASSIGNMENT",
            "Duplicate assignment detected for this booth, surveyor, and date.",
        ) from None

    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="daily_assignment.created",
        target_type="booth_daily_assignment",
        target_id=row.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)
    return _to_daily_out(db, row)


def update_daily_assignment(
    db: Session,
    *,
    daily_id: UUID,
    payload: DailyAssignmentUpdateRequest,
    actor_user_id: UUID,
    request_id: str,
) -> DailyAssignmentOut:
    row = db.get(BoothDailyAssignment, daily_id)
    if row is None:
        raise AppError(404, "DAILY_ASSIGNMENT_NOT_FOUND", "Daily assignment not found.")
    if row.status in ("completed", "cancelled"):
        raise AppError(
            409,
            "ASSIGNMENT_LOCKED",
            f"Cannot modify an assignment in '{row.status}' state.",
        )

    if payload.field_worker_id is not None:
        _validate_active_surveyor(db, payload.field_worker_id)
        row.field_worker_id = payload.field_worker_id
    if payload.assignment_date is not None:
        row.assignment_date = payload.assignment_date
    if payload.instruction is not None:
        row.instruction = _validate_no_pii_instruction(payload.instruction)
    row.updated_by = actor_user_id

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise AppError(
            409,
            "DUPLICATE_DAILY_ASSIGNMENT",
            "Another active assignment already exists for this booth, surveyor, and date.",
        ) from None

    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="daily_assignment.updated",
        target_type="booth_daily_assignment",
        target_id=row.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)
    return _to_daily_out(db, row)


def cancel_daily_assignment(
    db: Session,
    *,
    daily_id: UUID,
    actor_user_id: UUID,
    request_id: str,
) -> DailyAssignmentOut:
    row = db.get(BoothDailyAssignment, daily_id)
    if row is None:
        raise AppError(404, "DAILY_ASSIGNMENT_NOT_FOUND", "Daily assignment not found.")
    if row.status == "cancelled":
        return _to_daily_out(db, row)
    if row.status == "completed":
        raise AppError(409, "ASSIGNMENT_LOCKED", "Completed assignments cannot be cancelled.")

    row.status = "cancelled"
    row.cancelled_by = actor_user_id
    row.cancelled_at = utc_now()
    row.updated_by = actor_user_id

    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="daily_assignment.cancelled",
        target_type="booth_daily_assignment",
        target_id=row.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)
    return _to_daily_out(db, row)


def list_surveyor_daily_assignments(
    db: Session, *, field_worker_id: UUID
) -> list[DailyAssignmentOut]:
    rows = list(
        db.scalars(
            select(BoothDailyAssignment)
            .where(
                BoothDailyAssignment.field_worker_id == field_worker_id,
                BoothDailyAssignment.status != "cancelled",
            )
            .order_by(
                BoothDailyAssignment.assignment_date.desc(), BoothDailyAssignment.created_at.desc()
            )
        )
    )
    return [_to_daily_out(db, r) for r in rows]


def accept_surveyor_daily_assignment(
    db: Session, *, daily_id: UUID, field_worker_id: UUID, request_id: str
) -> DailyAssignmentOut:
    row = db.get(BoothDailyAssignment, daily_id)
    if row is None or row.field_worker_id != field_worker_id:
        raise AppError(404, "DAILY_ASSIGNMENT_NOT_FOUND", "Daily assignment not found.")
    if row.status == "cancelled":
        raise AppError(409, "ASSIGNMENT_CANCELLED", "Cancelled assignment cannot be accepted.")
    if row.status == "assigned":
        row.status = "accepted"
        row.updated_by = field_worker_id
        record_audit_event(
            db,
            actor_user_id=field_worker_id,
            action="daily_assignment.accepted",
            target_type="booth_daily_assignment",
            target_id=row.id,
            outcome="success",
            request_id=request_id,
        )
        db.commit()
        db.refresh(row)
    return _to_daily_out(db, row)


def start_surveyor_daily_assignment(
    db: Session,
    *,
    daily_id: UUID,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
    request_id: str,
) -> Assignment:
    row = db.get(BoothDailyAssignment, daily_id)
    if row is None or row.field_worker_id != field_worker_id:
        raise AppError(404, "DAILY_ASSIGNMENT_NOT_FOUND", "Daily assignment not found.")
    if row.status == "cancelled":
        raise AppError(409, "ASSIGNMENT_CANCELLED", "Cancelled assignment cannot be started.")
    if row.booth_id not in authorized_booths:
        raise AppError(403, "SCOPE_DENIED", "Booth is outside your authorised scope.")

    if row.status in ("assigned", "accepted"):
        row.status = "in_progress"
        row.updated_by = field_worker_id
        db.commit()

    return start_anonymous_booth_interview(
        db,
        booth_id=row.booth_id,
        field_worker_id=field_worker_id,
        authorized_booths=authorized_booths,
        is_synthetic=True,
        request_id=request_id,
    )
