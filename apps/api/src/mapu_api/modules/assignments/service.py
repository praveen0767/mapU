import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.access_control.policy import ROLE_FIELD_WORKER
from mapu_api.modules.assignments.formatting import (
    format_short_booth_address,
    format_short_elector_address,
    format_voter_name,
)
from mapu_api.modules.assignments.models import Assignment, BoothElector, HouseholdReference
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.consent.models import ConsentDisposition
from mapu_api.modules.organisation.models import (
    AuditEvent,
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)
from mapu_api.modules.questionnaires.models import Question, SurveyVersion
from mapu_api.modules.questionnaires.workflow import derive_workflow_config
from mapu_api.modules.surveys.models import Response, Visit


def _generate_reference_code(prefix: str = "HH") -> str:
    # Cryptographically secure random non-identifying token (no name, EPIC, or address)
    token_len = 6 if prefix == "ANON" else 5
    return f"{prefix}-{secrets.token_hex(token_len).upper()}"


def _verify_field_worker_for_booth(db: Session, *, field_worker_id: UUID, booth: Booth) -> User:
    worker = db.get(User, field_worker_id)
    if worker is None or worker.status != "active":
        raise AppError(400, "INVALID_FIELD_WORKER", "Field worker account is not active.")
    has_role = db.scalar(
        select(UserRole.id).where(
            UserRole.user_id == field_worker_id,
            UserRole.role_code == ROLE_FIELD_WORKER,
            UserRole.revoked_at.is_(None),
        )
    )
    if has_role is None:
        raise AppError(
            400,
            "INVALID_FIELD_WORKER",
            "Target user does not hold the FIELD_WORKER role.",
        )
    now = datetime.now(UTC)
    has_scope = db.scalar(
        select(UserGeographicScope.id).where(
            UserGeographicScope.user_id == field_worker_id,
            UserGeographicScope.constituency_id == booth.constituency_id,
            (UserGeographicScope.booth_id.is_(None)) | (UserGeographicScope.booth_id == booth.id),
            (UserGeographicScope.expires_at.is_(None)) | (UserGeographicScope.expires_at > now),
        )
    )
    if has_scope is None:
        raise AppError(
            400,
            "WORKER_OUT_OF_SCOPE",
            "Field worker does not have geographic scope for this booth.",
        )
    return worker


def create_household_references(
    db: Session,
    *,
    actor_user_id: UUID,
    booth_id: UUID,
    count: int,
    is_synthetic: bool,
    request_id: str,
) -> list[HouseholdReference]:
    booth = db.get(Booth, booth_id)
    if booth is None or booth.status != "active":
        raise AppError(404, "BOOTH_NOT_FOUND", "Active booth not found.")

    created: list[HouseholdReference] = []
    for _ in range(count):
        code = _generate_reference_code()
        while db.scalar(
            select(HouseholdReference.id).where(HouseholdReference.reference_code == code)
        ):
            code = _generate_reference_code()
        ref = HouseholdReference(
            booth_id=booth_id,
            reference_code=code,
            status="available",
            is_synthetic=is_synthetic,
            created_by=actor_user_id,
        )
        db.add(ref)
        db.flush()
        record_audit_event(
            db,
            actor_user_id=actor_user_id,
            action="reference.created",
            target_type="household_reference",
            target_id=ref.id,
            outcome="success",
            request_id=request_id,
        )
        created.append(ref)

    db.commit()
    for ref in created:
        db.refresh(ref)
    return created


def create_assignment(
    db: Session,
    *,
    actor_user_id: UUID,
    household_reference_id: UUID,
    field_worker_id: UUID,
    request_id: str,
) -> Assignment:
    ref = db.get(HouseholdReference, household_reference_id)
    if ref is None:
        raise AppError(404, "REFERENCE_NOT_FOUND", "Household reference not found.")
    if ref.status != "available":
        raise AppError(
            409,
            "REFERENCE_NOT_AVAILABLE",
            f"Household reference is in '{ref.status}' state and cannot be assigned.",
        )
    booth = db.get(Booth, ref.booth_id)
    if booth is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found.")

    _verify_field_worker_for_booth(db, field_worker_id=field_worker_id, booth=booth)

    assignment = Assignment(
        household_reference_id=ref.id,
        booth_id=booth.id,
        field_worker_id=field_worker_id,
        assigned_by=actor_user_id,
        status="assigned",
    )
    ref.status = "assigned"
    db.add(assignment)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="assignment.created",
        target_type="assignment",
        target_id=assignment.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def reassign_work(
    db: Session,
    *,
    actor_user_id: UUID,
    assignment_id: UUID,
    new_field_worker_id: UUID,
    request_id: str,
) -> Assignment:
    old = db.get(Assignment, assignment_id)
    if old is None:
        raise AppError(404, "ASSIGNMENT_NOT_FOUND", "Assignment not found.")
    if old.status not in ("assigned", "pending") or old.valid_to is not None:
        raise AppError(
            409,
            "REASSIGNMENT_NOT_ALLOWED",
            f"Assignment in '{old.status}' status cannot be reassigned.",
        )
    consent = db.scalar(
        select(ConsentDisposition.id).where(ConsentDisposition.assignment_id == old.id)
    )
    if consent is not None:
        raise AppError(
            409,
            "REASSIGNMENT_NOT_ALLOWED",
            "Cannot reassign an assignment after consent disposition has been recorded.",
        )
    booth = db.get(Booth, old.booth_id)
    if booth is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found.")

    _verify_field_worker_for_booth(db, field_worker_id=new_field_worker_id, booth=booth)

    now = datetime.now(UTC)
    old.status = "reassigned"
    old.valid_to = now

    new_assignment = Assignment(
        household_reference_id=old.household_reference_id,
        booth_id=old.booth_id,
        field_worker_id=new_field_worker_id,
        assigned_by=actor_user_id,
        status="assigned",
        valid_from=now,
    )
    db.add(new_assignment)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="assignment.reassigned",
        target_type="assignment",
        target_id=new_assignment.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(new_assignment)
    return new_assignment


def enrich_assignments(db: Session, rows: list[Assignment]) -> list[dict]:
    if not rows:
        return []
    ref_ids = {r.household_reference_id for r in rows}
    booth_ids = {r.booth_id for r in rows}
    worker_ids = {r.field_worker_id for r in rows}
    elector_ids = {r.elector_id for r in rows if r.elector_id is not None}
    assignment_ids = [r.id for r in rows]

    refs = {
        x.id: x.reference_code
        for x in db.scalars(select(HouseholdReference).where(HouseholdReference.id.in_(ref_ids)))
    }
    booths = {
        x.id: (x.code, x.display_name)
        for x in db.scalars(select(Booth).where(Booth.id.in_(booth_ids)))
    }
    electors = (
        {x.id: x for x in db.scalars(select(BoothElector).where(BoothElector.id.in_(elector_ids)))}
        if elector_ids
        else {}
    )
    workers = {
        x.id: x.display_name for x in db.scalars(select(User).where(User.id.in_(worker_ids)))
    }
    consents = {
        x.assignment_id: x.outcome
        for x in db.scalars(
            select(ConsentDisposition).where(ConsentDisposition.assignment_id.in_(assignment_ids))
        )
    }
    visits = list(db.scalars(select(Visit).where(Visit.household_reference_id.in_(ref_ids))))
    visit_map: dict[tuple[UUID, int], str] = {
        (v.household_reference_id, v.visit_number): v.status for v in visits
    }

    result = []
    for r in rows:
        el = electors.get(r.elector_id) if r.elector_id is not None else None
        b_code, b_name = booths.get(r.booth_id, (None, None))
        result.append(
            {
                "id": r.id,
                "household_reference_id": r.household_reference_id,
                "reference_code": refs.get(r.household_reference_id),
                "booth_id": r.booth_id,
                "booth_code": b_code,
                "booth_short": format_short_booth_address(b_code, b_name),
                "elector_id": r.elector_id,
                "elector_serial": el.serial_number if el else None,
                "elector_name": format_voter_name(el.full_name) if el else None,
                "elector_address": el.address if el else None,
                "short_address": (
                    format_short_elector_address(el.house_no, el.section_name, el.address)
                    if el
                    else None
                ),
                "field_worker_id": r.field_worker_id,
                "field_worker_name": workers.get(r.field_worker_id),
                "assigned_by": r.assigned_by,
                "status": r.status,
                "valid_from": r.valid_from,
                "valid_to": r.valid_to,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
                "consent_outcome": consents.get(r.id),
                "visit1_status": visit_map.get((r.household_reference_id, 1)),
                "visit2_status": visit_map.get((r.household_reference_id, 2)),
            }
        )
    return result


def list_surveyor_booths(
    db: Session,
    *,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
) -> list[dict]:
    """Return booth-level operational summaries for an authenticated FIELD_WORKER."""
    if not authorized_booths:
        return []

    booths_rows = db.execute(
        select(Booth, Constituency)
        .join(Constituency, Constituency.id == Booth.constituency_id)
        .where(Booth.id.in_(authorized_booths))
        .order_by(Constituency.code, Booth.code)
    ).all()

    active_sv = db.scalar(
        select(SurveyVersion)
        .where(SurveyVersion.status == "published")
        .order_by(SurveyVersion.published_at.desc())
    )
    if active_sv is not None:
        active_questions = list(
            db.scalars(select(Question).where(Question.survey_version_id == active_sv.id))
        )
        wf = derive_workflow_config(active_questions)
        active_q = {
            "id": active_sv.id,
            "code": active_sv.code,
            "version_number": active_sv.version_number,
            "title": active_sv.title,
            "workflow_mode": wf.workflow_mode,
            "visit_count": wf.visit_count,
            "requires_visit_2": wf.requires_visit_2,
        }
    else:
        active_q = None

    assignments = list(
        db.scalars(
            select(Assignment).where(
                Assignment.field_worker_id == field_worker_id,
                Assignment.booth_id.in_(authorized_booths),
                Assignment.status != "reassigned",
            )
        )
    )
    asg_by_booth: dict[UUID, list[Assignment]] = {}
    asg_ids: list[UUID] = []
    for a in assignments:
        asg_by_booth.setdefault(a.booth_id, []).append(a)
        asg_ids.append(a.id)

    visits_by_asg: dict[UUID, list[Visit]] = {}
    if asg_ids:
        for v in db.scalars(select(Visit).where(Visit.assignment_id.in_(asg_ids))):
            visits_by_asg.setdefault(v.assignment_id, []).append(v)

    consents_by_asg: dict[UUID, ConsentDisposition] = {}
    if asg_ids:
        for c in db.scalars(
            select(ConsentDisposition).where(ConsentDisposition.assignment_id.in_(asg_ids))
        ):
            consents_by_asg[c.assignment_id] = c

    elector_counts_by_booth: dict[UUID, int] = {
        bid: int(cnt)
        for bid, cnt in db.execute(
            select(BoothElector.booth_id, func.count(BoothElector.id))
            .where(BoothElector.booth_id.in_(authorized_booths))
            .group_by(BoothElector.booth_id)
        ).all()
    }

    items: list[dict] = []
    for booth, constituency in booths_rows:
        b_asgs = asg_by_booth.get(booth.id, [])
        b_visits = [v for a in b_asgs for v in visits_by_asg.get(a.id, [])]
        b_consents = [consents_by_asg[a.id] for a in b_asgs if a.id in consents_by_asg]

        submitted_visits = sum(1 for v in b_visits if v.status == "submitted")
        draft_visits = sum(1 for v in b_visits if v.status == "draft")
        completed_workflows = sum(1 for a in b_asgs if a.status == "completed")
        pending_workflows = sum(
            1 for a in b_asgs if a.status in ("assigned", "pending", "in_progress")
        )
        declined_consents = sum(1 for a in b_asgs if a.status == "declined") or sum(
            1 for c in b_consents if c.outcome == "declined"
        )

        timestamps: list[datetime] = [a.updated_at for a in b_asgs]
        timestamps.extend(v.last_saved_at for v in b_visits)
        timestamps.extend(c.recorded_at for c in b_consents)
        last_activity = max(timestamps) if timestamps else None

        if pending_workflows > 0:
            asg_status = "in_progress"
        elif completed_workflows > 0 or submitted_visits > 0:
            asg_status = "active"
        else:
            asg_status = "ready"

        items.append(
            {
                "booth_id": booth.id,
                "booth_code": booth.code,
                "booth_name": booth.display_name,
                "booth_short": format_short_booth_address(booth.code, booth.display_name),
                "constituency_id": constituency.id,
                "constituency_code": constituency.code,
                "constituency_name": constituency.name,
                "source_reference": booth.source_reference,
                "booth_status": booth.status,
                "active_questionnaire": active_q,
                "assignment_status": asg_status,
                "total_electors": elector_counts_by_booth.get(booth.id, 0),
                "completed_electors": completed_workflows,
                "total_interviews": len(b_asgs),
                "submitted_visits": submitted_visits,
                "completed_workflows": completed_workflows,
                "pending_workflows": pending_workflows,
                "draft_visits": draft_visits,
                "declined_consents": declined_consents,
                "last_activity_at": last_activity,
            }
        )
    return items


def start_anonymous_booth_interview(
    db: Session,
    *,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
    booth_id: UUID,
    elector_id: UUID | None = None,
    is_synthetic: bool,
    request_id: str,
) -> dict:
    """Create (or resume if elector already has an active session) a booth interview."""
    if booth_id not in authorized_booths:
        raise AppError(
            403,
            "BOOTH_OUT_OF_SCOPE",
            "You are not authorised to conduct interviews at this booth.",
        )
    booth = db.get(Booth, booth_id)
    if booth is None or booth.status != "active":
        raise AppError(404, "BOOTH_NOT_FOUND", "Active booth not found.")

    active_sv = db.scalar(
        select(SurveyVersion)
        .where(SurveyVersion.status == "published")
        .order_by(SurveyVersion.published_at.desc())
    )
    if active_sv is None:
        raise AppError(
            400,
            "NO_ACTIVE_QUESTIONNAIRE",
            "No published questionnaire version is active.",
        )

    elector: BoothElector | None = None
    if elector_id is not None:
        elector = db.get(BoothElector, elector_id)
        if elector is None or str(elector.booth_id) != str(booth.id):
            raise AppError(404, "ELECTOR_NOT_FOUND", "Elector not found in this booth.")
        existing_asg = db.scalar(
            select(Assignment)
            .where(
                Assignment.elector_id == elector.id,
                Assignment.status.notin_(("reassigned", "cancelled")),
            )
            .order_by(Assignment.created_at.desc())
        )
        if existing_asg is not None:
            return enrich_assignments(db, [existing_asg])[0]
        if elector.availability_status != "available":
            elector.availability_status = "available"

    prefix = "ELC" if elector is not None else "ANON"
    code = _generate_reference_code(prefix)
    while db.scalar(select(HouseholdReference.id).where(HouseholdReference.reference_code == code)):
        code = _generate_reference_code(prefix)

    ref = HouseholdReference(
        booth_id=booth.id,
        reference_code=code,
        status="assigned",
        is_synthetic=elector.is_synthetic if elector is not None else is_synthetic,
        created_by=field_worker_id,
    )
    db.add(ref)
    db.flush()

    assignment = Assignment(
        household_reference_id=ref.id,
        booth_id=booth.id,
        elector_id=elector.id if elector is not None else None,
        field_worker_id=field_worker_id,
        assigned_by=field_worker_id,
        status="assigned",
    )
    db.add(assignment)
    db.flush()

    record_audit_event(
        db,
        actor_user_id=field_worker_id,
        action="elector.interview_started" if elector is not None else "interview.session_started",
        target_type="assignment",
        target_id=assignment.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(assignment)
    return enrich_assignments(db, [assignment])[0]


def list_booth_electors(
    db: Session,
    *,
    booth_id: UUID,
    search: str | None = None,
    status_filter: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    booth = db.get(Booth, booth_id)
    if booth is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found.")
    constituency = db.get(Constituency, booth.constituency_id)
    if constituency is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Constituency not found.")

    electors = list(
        db.scalars(
            select(BoothElector)
            .where(BoothElector.booth_id == booth.id)
            .order_by(BoothElector.serial_number.asc())
        )
    )
    elector_ids = [e.id for e in electors]

    asg_by_elector: dict[UUID, Assignment] = {}
    if elector_ids:
        for a in db.scalars(
            select(Assignment)
            .where(
                Assignment.elector_id.in_(elector_ids),
                Assignment.status.notin_(("reassigned", "cancelled")),
            )
            .order_by(Assignment.created_at.asc())
        ):
            if a.elector_id is not None:
                asg_by_elector[a.elector_id] = a

    asg_ids = [a.id for a in asg_by_elector.values()]
    ref_ids = [a.household_reference_id for a in asg_by_elector.values()]
    refs = (
        {
            r.id: r.reference_code
            for r in db.scalars(
                select(HouseholdReference).where(HouseholdReference.id.in_(ref_ids))
            )
        }
        if ref_ids
        else {}
    )
    consents = (
        {
            c.assignment_id: c
            for c in db.scalars(
                select(ConsentDisposition).where(ConsentDisposition.assignment_id.in_(asg_ids))
            )
        }
        if asg_ids
        else {}
    )
    visits_by_asg: dict[UUID, dict[int, Visit]] = {}
    if asg_ids:
        for v in db.scalars(select(Visit).where(Visit.assignment_id.in_(asg_ids))):
            visits_by_asg.setdefault(v.assignment_id, {})[v.visit_number] = v

    all_rows: list[dict] = []
    completed_cnt = 0
    v1_completed_cnt = 0
    draft_cnt = 0
    declined_cnt = 0
    not_avail_cnt = 0
    not_started_cnt = 0

    sv_ids_in_booth = {
        v.survey_version_id for v_map in visits_by_asg.values() for v in v_map.values()
    }
    sv_req_v2: dict[UUID, bool] = {svid: False for svid in sv_ids_in_booth}
    if sv_ids_in_booth:
        for svid, stg in db.execute(
            select(Question.survey_version_id, Question.visit_stage).where(
                Question.survey_version_id.in_(sv_ids_in_booth)
            )
        ).all():
            if stg in ("visit_2", "both"):
                sv_req_v2[svid] = True

    for el in electors:
        a = asg_by_elector.get(el.id)
        cd = consents.get(a.id) if a else None
        v_map = visits_by_asg.get(a.id, {}) if a else {}
        v1 = v_map.get(1)
        v2 = v_map.get(2)

        consent_status = (
            cd.outcome
            if cd is not None
            else ("declined" if (a and a.status == "declined") else "pending")
        )
        v1_st = (
            "submitted"
            if (v1 and v1.status == "submitted")
            else ("draft" if (v1 and v1.status == "draft") else "not_started")
        )
        v2_st = (
            "submitted"
            if (v2 and v2.status == "submitted")
            else ("draft" if (v2 and v2.status == "draft") else "not_started")
        )

        if consent_status == "declined":
            chk = "declined"
            declined_cnt += 1
        elif v2_st == "submitted" or (a and a.status == "completed"):
            chk = "visit_2_completed" if v2_st == "submitted" else "completed"
            completed_cnt += 1
        elif v2_st == "draft" or v1_st == "draft":
            chk = "draft"
            draft_cnt += 1
        elif v1_st == "submitted":
            v1_req_v2 = sv_req_v2.get(v1.survey_version_id, True) if v1 else True
            if not v1_req_v2:
                chk = "completed"
                completed_cnt += 1
            else:
                chk = "visit_1_completed"
                v1_completed_cnt += 1
        elif el.availability_status == "not_available":
            chk = "not_available"
            not_avail_cnt += 1
        else:
            chk = "not_started"
            not_started_cnt += 1

        ts = [el.updated_at]
        if a:
            ts.append(a.updated_at)
        if cd:
            ts.append(cd.recorded_at)
        if v1:
            ts.append(v1.last_saved_at)
        if v2:
            ts.append(v2.last_saved_at)

        booth_short = format_short_booth_address(booth.code, booth.display_name)
        all_rows.append(
            {
                "elector_id": el.id,
                "booth_id": booth.id,
                "booth_code": booth.code,
                "booth_short": booth_short,
                "serial_number": el.serial_number,
                "full_name": format_voter_name(el.full_name) or el.full_name,
                "relative_name": format_voter_name(el.relative_name),
                "relative_type": el.relative_type,
                "house_no": el.house_no,
                "address": el.address,
                "short_address": format_short_elector_address(
                    el.house_no, el.section_name, el.address
                ),
                "age": el.age,
                "gender": el.gender,
                "epic_no": el.epic_no,
                "availability_status": el.availability_status,
                "is_synthetic": el.is_synthetic,
                "assignment_id": a.id if a else None,
                "reference_code": refs.get(a.household_reference_id) if a else None,
                "consent_status": consent_status,
                "visit_1_status": v1_st,
                "visit_2_status": v2_st,
                "checkin_status": chk,
                "last_updated_at": max(ts) if ts else None,
            }
        )

    filtered = all_rows
    if search and search.strip():
        import re
        import unicodedata

        def _norm_text(val: str) -> str:
            cleaned = unicodedata.normalize("NFKC", val).lower()
            cleaned = re.sub(r"[^\w\s]", " ", cleaned)
            return " ".join(cleaned.split())

        tokens = _norm_text(search).split()
        if tokens:
            filtered = [
                r
                for r in filtered
                if all(
                    tok
                    in _norm_text(
                        " ".join(
                            [
                                r["full_name"],
                                r.get("relative_name") or "",
                                r["address"],
                                r["short_address"],
                                r["epic_no"] or "",
                                str(r["serial_number"]),
                                r["reference_code"] or "",
                            ]
                        )
                    )
                    for tok in tokens
                )
            ]
    if status_filter and status_filter.strip().lower() != "all":
        target = status_filter.strip().lower()
        filtered = [r for r in filtered if r["checkin_status"] == target]

    total = len(filtered)
    paged = filtered[offset : offset + limit]
    pending_cnt = not_started_cnt + v1_completed_cnt + draft_cnt

    return {
        "booth_id": booth.id,
        "booth_code": booth.code,
        "booth_name": booth.display_name,
        "booth_short": format_short_booth_address(booth.code, booth.display_name),
        "constituency_code": constituency.code,
        "constituency_name": constituency.name,
        "total_electors": len(electors),
        "completed_count": completed_cnt,
        "visit_1_completed_count": v1_completed_cnt,
        "draft_count": draft_cnt,
        "pending_count": pending_cnt,
        "declined_count": declined_cnt,
        "not_available_count": not_avail_cnt,
        "not_started_count": not_started_cnt,
        "items": paged,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def update_elector_availability(
    db: Session,
    *,
    actor_user_id: UUID,
    booth_id: UUID,
    elector_id: UUID,
    availability_status: str,
    request_id: str,
) -> dict:
    el = db.get(BoothElector, elector_id)
    if el is None or str(el.booth_id) != str(booth_id):
        raise AppError(404, "ELECTOR_NOT_FOUND", "Elector not found in this booth.")
    el.availability_status = availability_status
    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="elector.availability_updated",
        target_type="booth_elector",
        target_id=el.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(el)
    return {
        "elector_id": str(el.id),
        "availability_status": el.availability_status,
        "updated_at": el.updated_at.isoformat(),
    }


def get_surveyor_dashboard(
    db: Session,
    *,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
) -> dict:
    """Return real PostgreSQL daily operational overview, editable drafts, and Visit 2 follow-ups."""
    now = datetime.now(UTC)
    booths = list_surveyor_booths(
        db,
        field_worker_id=field_worker_id,
        authorized_booths=authorized_booths,
    )

    constituencies_seen: dict[str, str] = {}
    for b in booths:
        constituencies_seen[b["constituency_code"]] = b["constituency_name"]
    constituencies = [{"code": k, "name": v} for k, v in sorted(constituencies_seen.items())]
    active_q = booths[0]["active_questionnaire"] if booths else None

    if not authorized_booths:
        return {
            "generated_at": now,
            "last_sync_at": None,
            "constituencies": [],
            "active_questionnaire": active_q,
            "assigned_booths_count": 0,
            "interviews_started": 0,
            "interviews_completed": 0,
            "submitted_visits": 0,
            "draft_interviews": 0,
            "visit_1_pending": 0,
            "visit_2_pending": 0,
            "declined_consents": 0,
            "failed_submissions_count": 0,
            "booths": [],
            "drafts": [],
            "visit_2_followups": [],
        }

    assignments = list(
        db.scalars(
            select(Assignment)
            .where(
                Assignment.field_worker_id == field_worker_id,
                Assignment.booth_id.in_(authorized_booths),
                Assignment.status != "reassigned",
            )
            .order_by(Assignment.updated_at.desc())
        )
    )
    asg_ids = [a.id for a in assignments]
    ref_ids = {a.household_reference_id for a in assignments}

    refs_map = (
        {
            r.id: r.reference_code
            for r in db.scalars(
                select(HouseholdReference).where(HouseholdReference.id.in_(ref_ids))
            )
        }
        if ref_ids
        else {}
    )
    booth_meta = {b["booth_id"]: (b["booth_code"], b["booth_name"]) for b in booths}

    visits = (
        list(
            db.scalars(
                select(Visit)
                .where(Visit.assignment_id.in_(asg_ids))
                .order_by(Visit.last_saved_at.desc())
            )
        )
        if asg_ids
        else []
    )
    visits_by_asg: dict[UUID, dict[int, Visit]] = {}
    for v in visits:
        visits_by_asg.setdefault(v.assignment_id, {})[v.visit_number] = v

    draft_visits_objs = [v for v in visits if v.status == "draft"]
    draft_visit_ids = [v.id for v in draft_visits_objs]
    draft_sv_ids = {v.survey_version_id for v in draft_visits_objs}

    sv_map = (
        {
            sv.id: sv
            for sv in db.scalars(select(SurveyVersion).where(SurveyVersion.id.in_(draft_sv_ids)))
        }
        if draft_sv_ids
        else {}
    )
    stage_q_counts: dict[tuple[UUID, int], int] = {}
    if draft_sv_ids:
        q_rows = db.execute(
            select(Question.survey_version_id, Question.visit_stage).where(
                Question.survey_version_id.in_(draft_sv_ids)
            )
        ).all()
        for svid, stg in q_rows:
            if stg in ("visit_1", "both"):
                stage_q_counts[(svid, 1)] = stage_q_counts.get((svid, 1), 0) + 1
            if stg in ("visit_2", "both"):
                stage_q_counts[(svid, 2)] = stage_q_counts.get((svid, 2), 0) + 1

    resp_counts: dict[UUID, int] = {}
    if draft_visit_ids:
        for vid, cnt in db.execute(
            select(Response.visit_id, func.count(Response.id))
            .where(Response.visit_id.in_(draft_visit_ids))
            .group_by(Response.visit_id)
        ).all():
            resp_counts[vid] = int(cnt)

    asg_booth_lookup = {a.id: a.booth_id for a in assignments}
    asg_elector_ids = {a.elector_id for a in assignments if a.elector_id is not None}
    asg_electors = (
        {
            e.id: e
            for e in db.scalars(select(BoothElector).where(BoothElector.id.in_(asg_elector_ids)))
        }
        if asg_elector_ids
        else {}
    )
    asg_elector_map = {a.id: asg_electors.get(a.elector_id) for a in assignments if a.elector_id}

    drafts_out = []
    for v in draft_visits_objs:
        bid = asg_booth_lookup.get(v.assignment_id)
        b_code, b_name = booth_meta.get(bid, ("", "")) if bid else ("", "")
        sv = sv_map.get(v.survey_version_id)
        el = asg_elector_map.get(v.assignment_id)
        drafts_out.append(
            {
                "visit_id": v.id,
                "assignment_id": v.assignment_id,
                "reference_code": refs_map.get(v.household_reference_id, ""),
                "elector_name": format_voter_name(el.full_name) if el else None,
                "short_address": (
                    format_short_elector_address(el.house_no, el.section_name, el.address)
                    if el
                    else None
                ),
                "booth_id": bid,
                "booth_code": b_code,
                "booth_name": b_name,
                "booth_short": format_short_booth_address(b_code, b_name),
                "survey_version_id": v.survey_version_id,
                "survey_title": sv.title if sv else "",
                "survey_version_number": sv.version_number if sv else 1,
                "visit_number": v.visit_number,
                "answered_count": resp_counts.get(v.id, 0),
                "total_questions": stage_q_counts.get((v.survey_version_id, v.visit_number), 0),
                "version_lock": v.version_lock,
                "last_saved_at": v.last_saved_at,
            }
        )

    visit_1_pending = 0
    visit_2_pending = 0
    visit_2_followups = []
    v1_sv_ids = {
        v_map[1].survey_version_id
        for v_map in visits_by_asg.values()
        if 1 in v_map and v_map[1].status == "submitted"
    }
    v1_req_v2_map: dict[UUID, bool] = {svid: False for svid in v1_sv_ids}
    if v1_sv_ids:
        for svid, stg in db.execute(
            select(Question.survey_version_id, Question.visit_stage).where(
                Question.survey_version_id.in_(v1_sv_ids)
            )
        ).all():
            if stg in ("visit_2", "both"):
                v1_req_v2_map[svid] = True

    for a in assignments:
        if a.status in ("declined", "cancelled", "completed"):
            continue
        v_map = visits_by_asg.get(a.id, {})
        v1 = v_map.get(1)
        v2 = v_map.get(2)
        if v1 is None or v1.status != "submitted":
            visit_1_pending += 1
        elif v1_req_v2_map.get(v1.survey_version_id, True) and (
            v2 is None or v2.status != "submitted"
        ):
            visit_2_pending += 1
            b_code, b_name = booth_meta.get(a.booth_id, ("", ""))
            el = asg_elector_map.get(a.id)
            visit_2_followups.append(
                {
                    "assignment_id": a.id,
                    "reference_code": refs_map.get(a.household_reference_id, ""),
                    "elector_name": format_voter_name(el.full_name) if el else None,
                    "short_address": (
                        format_short_elector_address(el.house_no, el.section_name, el.address)
                        if el
                        else None
                    ),
                    "booth_id": a.booth_id,
                    "booth_code": b_code,
                    "booth_name": b_name,
                    "booth_short": format_short_booth_address(b_code, b_name),
                    "visit1_submitted_at": v1.submitted_at,
                }
            )

    cutoff_7d = now - timedelta(days=7)
    failed_count = int(
        db.scalar(
            select(func.count(AuditEvent.id)).where(
                AuditEvent.actor_user_id == field_worker_id,
                AuditEvent.occurred_at >= cutoff_7d,
                AuditEvent.outcome != "success",
                AuditEvent.target_type.in_(("visit", "consent_disposition", "assignment")),
            )
        )
        or 0
    )

    timestamps = [b["last_activity_at"] for b in booths if b["last_activity_at"] is not None]
    last_sync_at = max(timestamps) if timestamps else None

    return {
        "generated_at": now,
        "last_sync_at": last_sync_at,
        "constituencies": constituencies,
        "active_questionnaire": active_q,
        "assigned_booths_count": len(booths),
        "interviews_started": len(assignments),
        "interviews_completed": sum(1 for a in assignments if a.status == "completed"),
        "submitted_visits": sum(1 for v in visits if v.status == "submitted"),
        "draft_interviews": len(draft_visits_objs),
        "visit_1_pending": visit_1_pending,
        "visit_2_pending": visit_2_pending,
        "declined_consents": sum(1 for a in assignments if a.status == "declined"),
        "failed_submissions_count": failed_count,
        "booths": booths,
        "drafts": drafts_out,
        "visit_2_followups": visit_2_followups,
    }
