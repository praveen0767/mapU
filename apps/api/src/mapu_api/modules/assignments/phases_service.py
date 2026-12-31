from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.access_control.policy import ROLE_FIELD_WORKER
from mapu_api.modules.assignments.formatting import format_short_booth_address
from mapu_api.modules.assignments.models import (
    BoothElector,
    SurveyPhase,
    SurveyPhaseBooth,
    SurveyPhaseSurveyor,
)
from mapu_api.modules.assignments.phases_schemas import (
    PhaseBoothProgressOut,
    PhaseSurveyorOut,
    SurveyPhaseCreateRequest,
    SurveyPhaseDetailOut,
    SurveyPhaseSummaryOut,
)
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.organisation.models import Booth, Constituency, User, UserRole
from mapu_api.modules.surveys.models import Visit, VisitElector


def _compute_booth_progress_map(
    db: Session, booth_ids: set[UUID]
) -> dict[UUID, tuple[int, int, int, datetime | None]]:
    """Return booth_id -> (total_electors, completed_unique_voters, family_submissions, last_activity_at)."""
    if not booth_ids:
        return {}

    totals = {
        bid: int(cnt)
        for bid, cnt in db.execute(
            select(BoothElector.booth_id, func.count(BoothElector.id))
            .where(BoothElector.booth_id.in_(booth_ids))
            .group_by(BoothElector.booth_id)
        ).all()
    }

    submitted_rows = db.execute(
        select(
            BoothElector.booth_id,
            func.count(func.distinct(VisitElector.elector_id)),
            func.count(func.distinct(Visit.id)),
            func.max(Visit.submitted_at),
        )
        .join(VisitElector, VisitElector.elector_id == BoothElector.id)
        .join(Visit, Visit.id == VisitElector.visit_id)
        .where(
            BoothElector.booth_id.in_(booth_ids),
            VisitElector.consent_granted.is_(True),
            Visit.status == "submitted",
        )
        .group_by(BoothElector.booth_id)
    ).all()

    submitted_map = {
        bid: (int(voters), int(families), last_ts)
        for bid, voters, families, last_ts in submitted_rows
    }

    out: dict[UUID, tuple[int, int, int, datetime | None]] = {}
    for bid in booth_ids:
        total = totals.get(bid, 0)
        voters, families, last_ts = submitted_map.get(bid, (0, 0, None))
        out[bid] = (total, voters, families, last_ts)
    return out


def _build_phase_detail(db: Session, phase: SurveyPhase) -> SurveyPhaseDetailOut:
    const = db.get(Constituency, phase.constituency_id)
    const_code = const.code if const else ""
    const_name = const.name if const else ""

    pb_rows = db.execute(
        select(SurveyPhaseBooth, Booth)
        .join(Booth, Booth.id == SurveyPhaseBooth.booth_id)
        .where(SurveyPhaseBooth.phase_id == phase.id)
        .order_by(Booth.code.asc())
    ).all()
    booth_ids = {b.id for _, b in pb_rows}
    progress_map = _compute_booth_progress_map(db, booth_ids)

    booths_out: list[PhaseBoothProgressOut] = []
    total_electors = 0
    total_completed_voters = 0
    completed_booths = 0
    for pb, booth in pb_rows:
        t_el, c_voters, fam_subs, last_ts = progress_map.get(booth.id, (0, 0, 0, None))
        total_electors += t_el
        total_completed_voters += c_voters
        effective_status = pb.status
        if effective_status == "pending" and c_voters > 0:
            effective_status = "in_progress"
        if effective_status == "completed":
            completed_booths += 1
        pct = round((c_voters / t_el) * 100.0, 2) if t_el > 0 else 0.0
        booths_out.append(
            PhaseBoothProgressOut(
                booth_id=booth.id,
                booth_code=booth.code,
                booth_name=booth.display_name,
                booth_short=format_short_booth_address(
                    booth_code=booth.code, booth_name=booth.display_name
                ),
                status=effective_status,  # type: ignore[arg-type]
                total_electors=t_el,
                completed_unique_voters=c_voters,
                family_submissions=fam_subs,
                pending_voters=max(0, t_el - c_voters),
                coverage_pct=pct,
                last_activity_at=last_ts,
                completed_at=pb.completed_at,
                completion_reason=pb.completion_reason,
            )
        )

    ps_rows = db.execute(
        select(SurveyPhaseSurveyor, User)
        .join(User, User.id == SurveyPhaseSurveyor.field_worker_id)
        .where(SurveyPhaseSurveyor.phase_id == phase.id)
        .order_by(User.display_name.asc())
    ).all()
    surveyors_out = [
        PhaseSurveyorOut(
            field_worker_id=u.id,
            display_name=u.display_name,
            username=u.username,
            status=ps.status,  # type: ignore[arg-type]
            assigned_at=ps.assigned_at,
            removed_at=ps.removed_at,
        )
        for ps, u in ps_rows
    ]
    active_surveyors = sum(1 for s in surveyors_out if s.status == "active")
    overall_pct = (
        round((total_completed_voters / total_electors) * 100.0, 2) if total_electors > 0 else 0.0
    )

    return SurveyPhaseDetailOut(
        id=phase.id,
        code=phase.code,
        name=phase.name,
        description=phase.description,
        constituency_id=phase.constituency_id,
        constituency_code=const_code,
        constituency_name=const_name,
        status=phase.status,  # type: ignore[arg-type]
        planned_start_date=phase.planned_start_date,
        target_completion_date=phase.target_completion_date,
        activated_at=phase.activated_at,
        completed_at=phase.completed_at,
        completion_reason=phase.completion_reason,
        total_booths=len(booths_out),
        completed_booths=completed_booths,
        pending_booths=len(booths_out) - completed_booths,
        active_surveyor_count=active_surveyors,
        total_electors=total_electors,
        completed_unique_voters=total_completed_voters,
        coverage_pct=overall_pct,
        booth_codes=[b.booth_code for b in booths_out],
        created_at=phase.created_at,
        updated_at=phase.updated_at,
        booths=booths_out,
        surveyors=surveyors_out,
    )


def _validate_field_workers(db: Session, field_worker_ids: list[UUID]) -> None:
    if not field_worker_ids:
        return
    unique_ids = set(field_worker_ids)
    valid = set(
        db.scalars(
            select(User.id)
            .join(UserRole, UserRole.user_id == User.id)
            .where(
                User.id.in_(unique_ids),
                User.status == "active",
                UserRole.role_code == ROLE_FIELD_WORKER,
                UserRole.revoked_at.is_(None),
            )
        )
    )
    if len(valid) != len(unique_ids):
        raise AppError(
            422,
            "INVALID_SURVEYOR",
            "All assigned surveyors must be active FIELD_WORKER accounts.",
        )


def _validate_booths_in_constituency(
    db: Session, constituency_id: UUID, booth_ids: list[UUID]
) -> None:
    if not booth_ids:
        return
    unique_ids = set(booth_ids)
    rows = list(db.scalars(select(Booth).where(Booth.id.in_(unique_ids))))
    if len(rows) != len(unique_ids):
        raise AppError(404, "BOOTH_NOT_FOUND", "One or more booths were not found.")
    for b in rows:
        if b.constituency_id != constituency_id:
            raise AppError(
                422,
                "BOOTH_CONSTITUENCY_MISMATCH",
                f"Booth {b.code} does not belong to the phase's constituency.",
            )


def create_phase(
    db: Session,
    *,
    actor_user_id: UUID,
    payload: SurveyPhaseCreateRequest,
    request_id: str | None = None,
) -> SurveyPhaseDetailOut:
    const = db.get(Constituency, payload.constituency_id)
    if const is None:
        raise AppError(404, "CONSTITUENCY_NOT_FOUND", "Constituency not found.")
    code_norm = payload.code.strip().upper()
    if db.scalar(select(SurveyPhase.id).where(SurveyPhase.code == code_norm)) is not None:
        raise AppError(409, "PHASE_CODE_EXISTS", f"Phase code '{code_norm}' already exists.")

    _validate_booths_in_constituency(db, payload.constituency_id, payload.booth_ids)
    _validate_field_workers(db, payload.field_worker_ids)

    now = datetime.now(UTC)
    phase = SurveyPhase(
        code=code_norm,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        constituency_id=payload.constituency_id,
        status="draft",
        planned_start_date=payload.planned_start_date,
        target_completion_date=payload.target_completion_date,
        created_by=actor_user_id,
        updated_by=actor_user_id,
        created_at=now,
        updated_at=now,
    )
    db.add(phase)
    db.flush()

    for bid in dict.fromkeys(payload.booth_ids):
        db.add(
            SurveyPhaseBooth(
                phase_id=phase.id,
                booth_id=bid,
                status="pending",
                added_by=actor_user_id,
                added_at=now,
            )
        )
    for wid in dict.fromkeys(payload.field_worker_ids):
        db.add(
            SurveyPhaseSurveyor(
                phase_id=phase.id,
                field_worker_id=wid,
                status="active",
                assigned_by=actor_user_id,
                assigned_at=now,
            )
        )

    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="phase.created",
        target_type="survey_phase",
        target_id=phase.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(phase)
    return _build_phase_detail(db, phase)


def list_phases(db: Session, *, constituency_id: UUID | None = None) -> list[SurveyPhaseSummaryOut]:
    stmt = select(SurveyPhase).order_by(SurveyPhase.created_at.desc())
    if constituency_id is not None:
        stmt = stmt.where(SurveyPhase.constituency_id == constituency_id)
    phases = list(db.scalars(stmt))
    return [SurveyPhaseSummaryOut(**_build_phase_detail(db, p).model_dump()) for p in phases]


def get_phase_detail(db: Session, *, phase_id: UUID) -> SurveyPhaseDetailOut:
    phase = db.get(SurveyPhase, phase_id)
    if phase is None:
        raise AppError(404, "PHASE_NOT_FOUND", "Survey phase not found.")
    return _build_phase_detail(db, phase)


def list_surveyor_active_phases(
    db: Session, *, field_worker_id: UUID
) -> list[SurveyPhaseDetailOut]:
    phases = list(
        db.scalars(
            select(SurveyPhase)
            .join(SurveyPhaseSurveyor, SurveyPhaseSurveyor.phase_id == SurveyPhase.id)
            .where(
                SurveyPhaseSurveyor.field_worker_id == field_worker_id,
                SurveyPhaseSurveyor.status == "active",
                SurveyPhase.status == "active",
            )
            .order_by(SurveyPhase.activated_at.desc().nullslast(), SurveyPhase.created_at.desc())
        )
    )
    return [_build_phase_detail(db, p) for p in phases]


def get_surveyor_phase_detail(
    db: Session, *, field_worker_id: UUID, phase_id: UUID
) -> SurveyPhaseDetailOut:
    phase = db.scalar(
        select(SurveyPhase)
        .join(SurveyPhaseSurveyor, SurveyPhaseSurveyor.phase_id == SurveyPhase.id)
        .where(
            SurveyPhase.id == phase_id,
            SurveyPhaseSurveyor.field_worker_id == field_worker_id,
            SurveyPhaseSurveyor.status == "active",
            SurveyPhase.status == "active",
        )
    )
    if phase is None:
        raise AppError(404, "PHASE_NOT_FOUND", "Active survey phase not found.")
    return _build_phase_detail(db, phase)


def _assert_phase_mutable(phase: SurveyPhase) -> None:
    if phase.status in ("completed", "cancelled"):
        raise AppError(
            409,
            "PHASE_LOCKED",
            f"Cannot modify a phase in '{phase.status}' status.",
        )


def transition_phase_status(
    db: Session,
    *,
    actor_user_id: UUID,
    phase_id: UUID,
    target_status: str,
    reason: str | None = None,
    request_id: str | None = None,
) -> SurveyPhaseDetailOut:
    phase = db.get(SurveyPhase, phase_id)
    if phase is None:
        raise AppError(404, "PHASE_NOT_FOUND", "Survey phase not found.")
    now = datetime.now(UTC)

    allowed_transitions = {
        "draft": {"active", "cancelled"},
        "active": {"paused", "completed", "cancelled"},
        "paused": {"active", "completed", "cancelled"},
        "completed": set(),
        "cancelled": set(),
    }
    if target_status not in allowed_transitions.get(phase.status, set()):
        raise AppError(
            409,
            "INVALID_PHASE_TRANSITION",
            f"Cannot transition phase from '{phase.status}' to '{target_status}'.",
        )

    phase.status = target_status
    phase.updated_by = actor_user_id
    phase.updated_at = now
    if target_status == "active" and phase.activated_at is None:
        phase.activated_at = now
    if target_status == "completed":
        phase.completed_at = now
        if reason:
            phase.completion_reason = reason.strip()

    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action=f"phase.{target_status}",
        target_type="survey_phase",
        target_id=phase.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(phase)
    return _build_phase_detail(db, phase)


def update_phase_schedule(
    db: Session,
    *,
    actor_user_id: UUID,
    phase_id: UUID,
    planned_start_date: date | None = None,
    target_completion_date: date | None = None,
    reason: str | None = None,
    request_id: str | None = None,
) -> SurveyPhaseDetailOut:
    phase = db.get(SurveyPhase, phase_id)
    if phase is None:
        raise AppError(404, "PHASE_NOT_FOUND", "Survey phase not found.")
    _assert_phase_mutable(phase)

    if (
        planned_start_date is not None
        and target_completion_date is not None
        and target_completion_date < planned_start_date
    ):
        raise AppError(
            422,
            "INVALID_DATE_RANGE",
            "Target completion date cannot be earlier than planned start date.",
        )

    now = datetime.now(UTC)
    phase.planned_start_date = planned_start_date
    phase.target_completion_date = target_completion_date
    phase.updated_by = actor_user_id
    phase.updated_at = now

    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="phase.schedule_updated",
        target_type="survey_phase",
        target_id=phase.id,
        outcome="success",
        metadata={
            "planned_start_date": planned_start_date.isoformat() if planned_start_date else None,
            "target_completion_date": (
                target_completion_date.isoformat() if target_completion_date else None
            ),
            "reason": reason.strip() if reason else None,
        },
        request_id=request_id,
    )
    db.commit()
    db.refresh(phase)
    return _build_phase_detail(db, phase)


def add_phase_booths(
    db: Session,
    *,
    actor_user_id: UUID,
    phase_id: UUID,
    booth_ids: list[UUID],
    request_id: str | None = None,
) -> SurveyPhaseDetailOut:
    phase = db.get(SurveyPhase, phase_id)
    if phase is None:
        raise AppError(404, "PHASE_NOT_FOUND", "Survey phase not found.")
    _assert_phase_mutable(phase)
    _validate_booths_in_constituency(db, phase.constituency_id, booth_ids)

    existing = set(
        db.scalars(select(SurveyPhaseBooth.booth_id).where(SurveyPhaseBooth.phase_id == phase.id))
    )
    now = datetime.now(UTC)
    for bid in dict.fromkeys(booth_ids):
        if bid not in existing:
            db.add(
                SurveyPhaseBooth(
                    phase_id=phase.id,
                    booth_id=bid,
                    status="pending",
                    added_by=actor_user_id,
                    added_at=now,
                )
            )
    phase.updated_by = actor_user_id
    phase.updated_at = now
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="phase.booths_added",
        target_type="survey_phase",
        target_id=phase.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return _build_phase_detail(db, phase)


def remove_phase_booth(
    db: Session,
    *,
    actor_user_id: UUID,
    phase_id: UUID,
    booth_id: UUID,
    request_id: str | None = None,
) -> SurveyPhaseDetailOut:
    phase = db.get(SurveyPhase, phase_id)
    if phase is None:
        raise AppError(404, "PHASE_NOT_FOUND", "Survey phase not found.")
    _assert_phase_mutable(phase)
    row = db.scalar(
        select(SurveyPhaseBooth).where(
            SurveyPhaseBooth.phase_id == phase.id,
            SurveyPhaseBooth.booth_id == booth_id,
        )
    )
    if row is None:
        raise AppError(404, "PHASE_BOOTH_NOT_FOUND", "Booth is not in this phase.")
    db.delete(row)
    phase.updated_by = actor_user_id
    phase.updated_at = datetime.now(UTC)
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="phase.booth_removed",
        target_type="survey_phase",
        target_id=phase.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return _build_phase_detail(db, phase)


def complete_phase_booth(
    db: Session,
    *,
    actor_user_id: UUID,
    phase_id: UUID,
    booth_id: UUID,
    reason: str | None = None,
    request_id: str | None = None,
) -> SurveyPhaseDetailOut:
    phase = db.get(SurveyPhase, phase_id)
    if phase is None:
        raise AppError(404, "PHASE_NOT_FOUND", "Survey phase not found.")
    _assert_phase_mutable(phase)
    row = db.scalar(
        select(SurveyPhaseBooth).where(
            SurveyPhaseBooth.phase_id == phase.id,
            SurveyPhaseBooth.booth_id == booth_id,
        )
    )
    if row is None:
        raise AppError(404, "PHASE_BOOTH_NOT_FOUND", "Booth is not in this phase.")
    now = datetime.now(UTC)
    row.status = "completed"
    row.completed_at = now
    row.completed_by = actor_user_id
    row.completion_reason = reason.strip() if reason else None
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="phase.booth_completed",
        target_type="survey_phase",
        target_id=phase.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return _build_phase_detail(db, phase)


def add_phase_surveyors(
    db: Session,
    *,
    actor_user_id: UUID,
    phase_id: UUID,
    field_worker_ids: list[UUID],
    request_id: str | None = None,
) -> SurveyPhaseDetailOut:
    phase = db.get(SurveyPhase, phase_id)
    if phase is None:
        raise AppError(404, "PHASE_NOT_FOUND", "Survey phase not found.")
    _assert_phase_mutable(phase)
    _validate_field_workers(db, field_worker_ids)

    now = datetime.now(UTC)
    for wid in dict.fromkeys(field_worker_ids):
        existing = db.scalar(
            select(SurveyPhaseSurveyor).where(
                SurveyPhaseSurveyor.phase_id == phase.id,
                SurveyPhaseSurveyor.field_worker_id == wid,
            )
        )
        if existing is None:
            db.add(
                SurveyPhaseSurveyor(
                    phase_id=phase.id,
                    field_worker_id=wid,
                    status="active",
                    assigned_by=actor_user_id,
                    assigned_at=now,
                )
            )
        elif existing.status != "active":
            existing.status = "active"
            existing.assigned_by = actor_user_id
            existing.assigned_at = now
            existing.removed_at = None
            existing.removed_by = None

    phase.updated_by = actor_user_id
    phase.updated_at = now
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="phase.surveyors_added",
        target_type="survey_phase",
        target_id=phase.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return _build_phase_detail(db, phase)


def remove_phase_surveyor(
    db: Session,
    *,
    actor_user_id: UUID,
    phase_id: UUID,
    field_worker_id: UUID,
    request_id: str | None = None,
) -> SurveyPhaseDetailOut:
    phase = db.get(SurveyPhase, phase_id)
    if phase is None:
        raise AppError(404, "PHASE_NOT_FOUND", "Survey phase not found.")
    _assert_phase_mutable(phase)
    row = db.scalar(
        select(SurveyPhaseSurveyor).where(
            SurveyPhaseSurveyor.phase_id == phase.id,
            SurveyPhaseSurveyor.field_worker_id == field_worker_id,
        )
    )
    if row is None:
        raise AppError(404, "PHASE_SURVEYOR_NOT_FOUND", "Surveyor is not in this phase.")
    now = datetime.now(UTC)
    row.status = "removed"
    row.removed_at = now
    row.removed_by = actor_user_id
    phase.updated_by = actor_user_id
    phase.updated_at = now
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="phase.surveyor_removed",
        target_type="survey_phase",
        target_id=phase.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return _build_phase_detail(db, phase)
