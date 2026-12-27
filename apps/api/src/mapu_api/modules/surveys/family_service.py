from __future__ import annotations

import json
import secrets
import unicodedata
from datetime import UTC, date, datetime, time, timedelta
from io import BytesIO
from uuid import UUID
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from sqlalchemy import String, and_, cast, delete, func, or_, select
from sqlalchemy.orm import Session, aliased, selectinload

from mapu_api.core.errors import AppError
from mapu_api.modules.assignments.formatting import (
    format_short_booth_address,
    format_short_elector_address,
    format_voter_name,
    voter_search_tokens,
)
from mapu_api.modules.assignments.models import (
    Assignment,
    BoothElector,
    HouseholdReference,
)
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.consent.models import ConsentDisposition, ConsentVersion
from mapu_api.modules.organisation.models import Booth, User
from mapu_api.modules.questionnaires.models import Question, QuestionOption, SurveyVersion
from mapu_api.modules.reports.daily_export import safe_excel_cell
from mapu_api.modules.surveys.family_schemas import (
    BoothPreferenceSummaryRowOut,
    ElectorSearchItemOut,
    FamilyAnswerOut,
    FamilyFeedbackIn,
    FamilyMemberOut,
    FamilyMembersSaveRequest,
    FamilySurveyDetailOut,
    FamilySurveyReportOut,
    FamilySurveyReportRowOut,
    FamilySurveySummaryOut,
    HouseholdMatchType,
    HouseholdSuggestionOut,
    SharedBoothIssuesIn,
)
from mapu_api.modules.surveys.models import (
    Response,
    ResponseSelectedOption,
    Visit,
    VisitElector,
)

_IST = ZoneInfo("Asia/Kolkata")


def _parse_json_model(raw: str | None, cls):
    if not raw:
        return cls()
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return cls.model_validate(data)
    except (ValueError, TypeError):
        return cls()
    return cls()


def search_electors_for_family(
    db: Session,
    *,
    authorized_booths: set[UUID],
    q: str,
    booth_id: UUID | None = None,
    limit: int = 20,
) -> list[ElectorSearchItemOut]:
    query_text = (q or "").strip()
    if not query_text or not authorized_booths:
        return []
    safe_limit = max(1, min(limit, 20))
    if booth_id is not None:
        if booth_id not in authorized_booths:
            raise AppError(403, "FORBIDDEN", "Booth is outside your authorised geographic scope.")
        target_booths = {booth_id}
    else:
        target_booths = authorized_booths

    stmt = (
        select(BoothElector, Booth)
        .join(Booth, Booth.id == BoothElector.booth_id)
        .where(BoothElector.booth_id.in_(target_booths))
    )

    tokens = voter_search_tokens(query_text)
    if query_text.isdigit():
        serial_num = int(query_text)
        stmt = stmt.where(
            or_(
                BoothElector.serial_number == serial_num,
                cast(BoothElector.serial_number, String).ilike(f"{query_text}%"),
                BoothElector.full_name.ilike(f"%{query_text}%"),
            )
        )
        stmt = stmt.order_by(
            (BoothElector.serial_number != serial_num),
            Booth.code,
            BoothElector.serial_number,
        )
    elif tokens:
        token_filters = []
        norm_name = func.replace(func.lower(BoothElector.full_name), "'", "")
        norm_rel = func.replace(func.lower(func.coalesce(BoothElector.relative_name, "")), "'", "")
        for tok in tokens:
            pattern = f"%{tok}%"
            token_filters.append(
                or_(
                    BoothElector.full_name.ilike(pattern),
                    norm_name.ilike(pattern),
                    BoothElector.relative_name.ilike(pattern),
                    norm_rel.ilike(pattern),
                    BoothElector.epic_no.ilike(pattern),
                    cast(BoothElector.serial_number, String).ilike(pattern),
                )
            )
        stmt = stmt.where(and_(*token_filters)).order_by(Booth.code, BoothElector.serial_number)
    else:
        return []

    rows = db.execute(stmt.limit(safe_limit)).all()
    if not rows:
        return []

    elector_ids = [be.id for be, _ in rows]
    submitted_rows = db.execute(
        select(VisitElector.elector_id, Visit.id)
        .join(Visit, Visit.id == VisitElector.visit_id)
        .where(
            VisitElector.elector_id.in_(elector_ids),
            Visit.status == "submitted",
        )
    ).all()
    submitted_map: dict[UUID, UUID] = {eid: vid for eid, vid in submitted_rows}

    out: list[ElectorSearchItemOut] = []
    for be, booth in rows:
        sub_vid = submitted_map.get(be.id)
        out.append(
            ElectorSearchItemOut(
                elector_id=be.id,
                booth_id=booth.id,
                booth_code=booth.code,
                booth_name=booth.display_name,
                booth_short=format_short_booth_address(
                    booth_code=booth.code, booth_name=booth.display_name
                ),
                serial_number=be.serial_number,
                full_name=format_voter_name(be.full_name) or be.full_name,
                relative_name=format_voter_name(be.relative_name) if be.relative_name else None,
                house_no=be.house_no,
                short_address=format_short_elector_address(
                    house_no=be.house_no,
                    section_name=be.section_name,
                    full_address=be.address,
                ),
                epic_no=be.epic_no,
                age=be.age,
                gender=be.gender,
                submitted_conflict=sub_vid is not None,
                submitted_visit_id=sub_vid,
            )
        )
    return out


def get_elector_for_family(
    db: Session,
    *,
    authorized_booths: set[UUID],
    elector_id: UUID,
) -> ElectorSearchItemOut:
    row = db.execute(
        select(BoothElector, Booth)
        .join(Booth, Booth.id == BoothElector.booth_id)
        .where(BoothElector.id == elector_id)
    ).first()
    if row is None:
        raise AppError(404, "ELECTOR_NOT_FOUND", "Voter not found.")
    be, booth = row
    if be.booth_id not in authorized_booths:
        raise AppError(403, "FORBIDDEN", "Voter booth is outside your authorised geographic scope.")
    sub_vid = db.scalar(
        select(Visit.id)
        .join(VisitElector, VisitElector.visit_id == Visit.id)
        .where(
            VisitElector.elector_id == be.id,
            VisitElector.consent_granted.is_(True),
            Visit.status == "submitted",
        )
    )
    return ElectorSearchItemOut(
        elector_id=be.id,
        booth_id=booth.id,
        booth_code=booth.code,
        booth_name=booth.display_name,
        booth_short=format_short_booth_address(
            booth_code=booth.code, booth_name=booth.display_name
        ),
        serial_number=be.serial_number,
        full_name=format_voter_name(be.full_name) or be.full_name,
        relative_name=format_voter_name(be.relative_name) if be.relative_name else None,
        house_no=be.house_no,
        short_address=format_short_elector_address(
            house_no=be.house_no,
            section_name=be.section_name,
            full_address=be.address,
        ),
        epic_no=be.epic_no,
        age=be.age,
        gender=be.gender,
        submitted_conflict=sub_vid is not None,
        submitted_visit_id=sub_vid,
    )


def _norm_household_text(value: str | None) -> str:
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    text = text.replace("'", "").replace("\u2019", "")
    cleaned = "".join(ch if ch.isalnum() else " " for ch in text)
    return " ".join(cleaned.split())


def _norm_house_no(value: str | None) -> str:
    norm = _norm_household_text(value).replace(" ", "")
    if norm in ("", "0", "na", "none", "nil"):
        return ""
    return norm


def get_household_suggestions(
    db: Session,
    *,
    authorized_booths: set[UUID],
    elector_id: UUID,
    limit: int = 10,
) -> list[HouseholdSuggestionOut]:
    safe_limit = max(1, min(limit, 20))
    primary = db.get(BoothElector, elector_id)
    if primary is None:
        raise AppError(404, "ELECTOR_NOT_FOUND", "Primary voter not found.")
    if primary.booth_id not in authorized_booths:
        raise AppError(403, "FORBIDDEN", "Voter booth is outside your authorised geographic scope.")

    p_name = _norm_household_text(primary.full_name)
    p_rel = _norm_household_text(primary.relative_name)
    p_house = _norm_house_no(primary.house_no)
    p_section = _norm_household_text(primary.section_name)

    sql_conds = []
    norm_sql_name = func.replace(func.lower(BoothElector.full_name), "'", "")
    norm_sql_rel = func.replace(func.lower(func.coalesce(BoothElector.relative_name, "")), "'", "")
    if p_name:
        first_tok = p_name.split()[0]
        if len(first_tok) >= 2:
            sql_conds.append(norm_sql_rel.ilike(f"%{first_tok}%"))
    if p_rel:
        first_tok = p_rel.split()[0]
        if len(first_tok) >= 2:
            sql_conds.append(norm_sql_name.ilike(f"%{first_tok}%"))
    if p_house:
        raw_h = (primary.house_no or "").strip()
        if raw_h:
            sql_conds.append(
                func.regexp_replace(
                    func.lower(func.coalesce(BoothElector.house_no, "")),
                    r"[^a-z0-9]",
                    "",
                    "g",
                )
                == p_house
            )

    if not sql_conds:
        return []

    rows = db.execute(
        select(BoothElector, Booth)
        .join(Booth, Booth.id == BoothElector.booth_id)
        .where(
            BoothElector.booth_id.in_(authorized_booths),
            BoothElector.id != primary.id,
            or_(*sql_conds),
        )
        .limit(min(safe_limit * 10, 200))
    ).all()
    if not rows:
        return []

    seen: set[UUID] = set()
    candidates: list[tuple[int, int, int, BoothElector, Booth, HouseholdMatchType, list[str]]] = []
    for be, booth in rows:
        if be.id in seen:
            continue
        seen.add(be.id)
        c_name = _norm_household_text(be.full_name)
        c_rel = _norm_household_text(be.relative_name)
        c_house = _norm_house_no(be.house_no)
        c_section = _norm_household_text(be.section_name)

        reasons: list[str] = []
        strong = False
        if p_name and c_rel and c_rel == p_name:
            strong = True
            reasons.append("Electoral roll lists primary voter as relative")
        if p_rel and c_name and c_name == p_rel:
            strong = True
            reasons.append("Electoral roll lists candidate as primary voter's relative")

        same_house = False
        if p_house and c_house and c_house == p_house:
            if p_section and c_section and c_section == p_section:
                same_house = True
                reasons.append("Matching house number and section")
            elif not p_section and not c_section and be.booth_id == primary.booth_id:
                same_house = True
                reasons.append("Matching house number in same booth")

        if not strong and not same_house:
            continue

        match_type: HouseholdMatchType = (
            "STRONG_ROLL_RELATIONSHIP_MATCH" if strong else "POSSIBLE_SAME_HOUSEHOLD"
        )
        rank = 0 if strong else 1
        booth_rank = 0 if be.booth_id == primary.booth_id else 1
        candidates.append((rank, booth_rank, be.serial_number, be, booth, match_type, reasons))

    if not candidates:
        return []

    candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    top = candidates[:safe_limit]

    elector_ids = [item[3].id for item in top]
    submitted_ids = set(
        db.scalars(
            select(VisitElector.elector_id)
            .join(Visit, Visit.id == VisitElector.visit_id)
            .where(
                VisitElector.elector_id.in_(elector_ids),
                VisitElector.consent_granted.is_(True),
                Visit.status == "submitted",
            )
        )
    )

    return [
        HouseholdSuggestionOut(
            elector_id=be.id,
            full_name=format_voter_name(be.full_name) or be.full_name,
            relative_name=format_voter_name(be.relative_name) if be.relative_name else None,
            serial_number=be.serial_number,
            booth_id=booth.id,
            booth_code=booth.code,
            booth_short=format_short_booth_address(
                booth_code=booth.code, booth_name=booth.display_name
            ),
            house_no=be.house_no,
            section_name=be.section_name,
            short_address=format_short_elector_address(
                house_no=be.house_no,
                section_name=be.section_name,
                full_address=be.address,
            ),
            match_type=match_type,
            match_reasons=reasons,
            already_submitted=be.id in submitted_ids,
            is_different_booth=be.booth_id != primary.booth_id,
        )
        for _rank, _booth_rank, _serial, be, booth, match_type, reasons in top
    ]


def _build_family_detail(db: Session, visit: Visit) -> FamilySurveyDetailOut:
    assignment = db.get(Assignment, visit.assignment_id)
    if assignment is None:
        raise AppError(404, "ASSIGNMENT_NOT_FOUND", "Assignment not found.")
    booth = db.get(Booth, assignment.booth_id)
    if booth is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found.")
    ref = db.get(HouseholdReference, visit.household_reference_id)

    ve_rows = list(
        db.execute(
            select(VisitElector, BoothElector, Booth)
            .join(BoothElector, BoothElector.id == VisitElector.elector_id)
            .join(Booth, Booth.id == BoothElector.booth_id)
            .where(VisitElector.visit_id == visit.id)
            .order_by(VisitElector.is_primary.desc(), BoothElector.serial_number.asc())
        ).all()
    )

    elector_ids = [ve.elector_id for ve, _, _ in ve_rows]
    conflict_ids: set[UUID] = set()
    if elector_ids:
        conflict_ids = set(
            db.scalars(
                select(VisitElector.elector_id)
                .join(Visit, Visit.id == VisitElector.visit_id)
                .where(
                    VisitElector.elector_id.in_(elector_ids),
                    VisitElector.visit_id != visit.id,
                    Visit.status == "submitted",
                )
            )
        )

    members = [
        FamilyMemberOut(
            id=ve.id,
            elector_id=be.id,
            booth_id=member_booth.id,
            booth_code=member_booth.code,
            booth_short=format_short_booth_address(
                booth_code=member_booth.code,
                booth_name=member_booth.display_name,
            ),
            serial_number=be.serial_number,
            full_name=format_voter_name(be.full_name) or be.full_name,
            relative_name=format_voter_name(be.relative_name) if be.relative_name else None,
            short_address=format_short_elector_address(
                house_no=be.house_no,
                section_name=be.section_name,
                full_address=be.address,
            ),
            is_primary=ve.is_primary,
            consent_granted=ve.consent_granted,
            consented_at=ve.consented_at,
            family_connection=ve.family_connection,
            colour_grade=ve.colour_grade,  # type: ignore[arg-type]
            personal_issue=ve.personal_issue,
            personal_issue_category=ve.personal_issue_category,
            follow_up_priority=ve.follow_up_priority,
            remarks=ve.remarks,
            response_status=ve.response_status,
            submitted_conflict=be.id in conflict_ids,
        )
        for ve, be, member_booth in ve_rows
    ]

    resp_rows = list(
        db.scalars(
            select(Response)
            .where(Response.visit_id == visit.id)
            .options(selectinload(Response.selected_options))
        )
    )
    answers = [
        FamilyAnswerOut(
            question_id=r.question_id,
            elector_id=r.elector_id,
            option_ids=[so.option_id for so in r.selected_options],
            yes_no_value=r.yes_no_value,
            numeric_value=r.numeric_value,
            text_value=r.text_value,
        )
        for r in resp_rows
    ]

    return FamilySurveyDetailOut(
        visit_id=visit.id,
        assignment_id=visit.assignment_id,
        household_reference_id=visit.household_reference_id,
        reference_code=ref.reference_code if ref else None,
        booth_id=booth.id,
        booth_code=booth.code,
        booth_name=booth.display_name,
        booth_short=format_short_booth_address(
            booth_code=booth.code, booth_name=booth.display_name
        ),
        survey_version_id=visit.survey_version_id,
        status=visit.status,  # type: ignore[arg-type]
        version_lock=visit.version_lock,
        consented_at=visit.consented_at,
        last_saved_at=visit.last_saved_at,
        submitted_at=visit.submitted_at,
        respondent_name=visit.respondent_name,
        respondent_name_consent_at=visit.respondent_name_consent_at,
        members=members,
        answers=answers,
        shared_booth_issues=_parse_json_model(visit.shared_booth_issues_json, SharedBoothIssuesIn),
        family_feedback=_parse_json_model(visit.family_feedback_json, FamilyFeedbackIn),
    )


def get_family_survey_detail(
    db: Session,
    *,
    visit_id: UUID,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
) -> FamilySurveyDetailOut:
    visit = db.get(Visit, visit_id)
    if visit is None or not visit.is_family_survey:
        raise AppError(404, "FAMILY_SURVEY_NOT_FOUND", "Family survey not found.")
    assignment = db.get(Assignment, visit.assignment_id)
    if (
        visit.field_worker_id != field_worker_id
        or assignment is None
        or assignment.booth_id not in authorized_booths
    ):
        raise AppError(404, "FAMILY_SURVEY_NOT_FOUND", "Family survey not found.")
    return _build_family_detail(db, visit)


def start_family_interview(
    db: Session,
    *,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
    primary_elector_id: UUID,
    booth_id: UUID | None = None,
    survey_version_id: UUID | None = None,
    consent_granted: bool = False,
    request_id: str | None = None,
) -> FamilySurveyDetailOut:
    elector = db.get(BoothElector, primary_elector_id)
    if elector is None:
        raise AppError(404, "ELECTOR_NOT_FOUND", "Primary voter not found.")
    if elector.booth_id not in authorized_booths:
        raise AppError(403, "FORBIDDEN", "Voter booth is outside your authorised geographic scope.")
    if booth_id is not None and booth_id != elector.booth_id:
        raise AppError(
            400,
            "BOOTH_MISMATCH",
            "Provided booth_id does not match the selected primary voter's booth.",
        )

    if consent_granted is not True:
        record_audit_event(
            db,
            actor_user_id=field_worker_id,
            action="family_interview.consent_declined",
            target_type="booth",
            target_id=elector.booth_id,
            outcome="declined",
            request_id=request_id,
        )
        db.commit()
        raise AppError(
            409,
            "CONSENT_DECLINED",
            "Explicit consent is required; no voter-linked survey record was created.",
        )

    submitted_existing = db.scalar(
        select(VisitElector.id)
        .join(Visit, Visit.id == VisitElector.visit_id)
        .where(
            VisitElector.elector_id == primary_elector_id,
            Visit.status == "submitted",
        )
    )
    if submitted_existing is not None:
        raise AppError(
            409,
            "ELECTOR_ALREADY_SUBMITTED",
            "This voter has already been included in a submitted survey.",
        )

    # Resume existing draft family interview for this surveyor & primary voter if present.
    existing_draft = db.scalar(
        select(Visit)
        .join(VisitElector, VisitElector.visit_id == Visit.id)
        .where(
            Visit.field_worker_id == field_worker_id,
            Visit.is_family_survey.is_(True),
            Visit.status == "draft",
            VisitElector.elector_id == primary_elector_id,
            VisitElector.is_primary.is_(True),
        )
    )
    if existing_draft is not None:
        return _build_family_detail(db, existing_draft)

    consent_version = db.scalar(
        select(ConsentVersion)
        .where(ConsentVersion.is_active.is_(True))
        .order_by(ConsentVersion.approved_at.desc())
    )
    if consent_version is None:
        raise AppError(409, "NO_ACTIVE_CONSENT", "No active consent notice is configured.")

    if survey_version_id is not None:
        sv = db.get(SurveyVersion, survey_version_id)
        if sv is None or sv.status != "published":
            raise AppError(
                409, "SURVEY_NOT_PUBLISHED", "Requested survey version is not published."
            )
    else:
        sv = db.scalar(
            select(SurveyVersion)
            .where(SurveyVersion.status == "published")
            .order_by(SurveyVersion.published_at.desc())
        )
        if sv is None:
            raise AppError(409, "NO_PUBLISHED_SURVEY", "No published survey version is active.")

    now = datetime.now(UTC)
    ref_code = f"FAM-{secrets.token_hex(4).upper()}"
    ref = HouseholdReference(
        booth_id=elector.booth_id,
        reference_code=ref_code,
        status="in_progress",
        is_synthetic=elector.is_synthetic,
        created_by=field_worker_id,
    )
    db.add(ref)
    db.flush()

    assignment = Assignment(
        household_reference_id=ref.id,
        booth_id=elector.booth_id,
        elector_id=elector.id,
        field_worker_id=field_worker_id,
        assigned_by=field_worker_id,
        status="in_progress",
        valid_from=now,
    )
    db.add(assignment)
    db.flush()

    disposition = ConsentDisposition(
        assignment_id=assignment.id,
        household_reference_id=ref.id,
        consent_version_id=consent_version.id,
        field_worker_id=field_worker_id,
        outcome="granted",
        recorded_at=now,
    )
    db.add(disposition)

    visit = Visit(
        household_reference_id=ref.id,
        assignment_id=assignment.id,
        field_worker_id=field_worker_id,
        survey_version_id=sv.id,
        consent_version_id=consent_version.id,
        visit_number=1,
        status="draft",
        version_lock=1,
        consented_at=now,
        started_at=now,
        last_saved_at=now,
        is_family_survey=True,
    )
    db.add(visit)
    db.flush()

    primary_member = VisitElector(
        visit_id=visit.id,
        elector_id=elector.id,
        is_primary=True,
        consent_granted=True,
        consented_at=now,
        family_connection="Self",
        colour_grade="not_recorded",
    )
    db.add(primary_member)
    record_audit_event(
        db,
        actor_user_id=field_worker_id,
        action="family_interview.started",
        target_type="visit",
        target_id=visit.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(visit)
    return _build_family_detail(db, visit)


def save_family_members_and_survey(
    db: Session,
    *,
    visit_id: UUID,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
    payload: FamilyMembersSaveRequest,
    idempotency_key: str | None = None,
    request_id: str | None = None,
) -> FamilySurveyDetailOut:
    visit = db.get(Visit, visit_id)
    if visit is None:
        raise AppError(404, "VISIT_NOT_FOUND", "Visit not found.")
    if (
        payload.submit
        and idempotency_key
        and visit.status == "submitted"
        and visit.idempotency_key == idempotency_key
        and visit.field_worker_id == field_worker_id
    ):
        return _build_family_detail(db, visit)
    assignment = db.get(Assignment, visit.assignment_id)
    if (
        visit.field_worker_id != field_worker_id
        or assignment is None
        or assignment.booth_id not in authorized_booths
    ):
        raise AppError(404, "VISIT_NOT_FOUND", "Visit not found.")
    if visit.status == "submitted":
        raise AppError(409, "VISIT_ALREADY_SUBMITTED", "Family survey has already been submitted.")
    if visit.version_lock != payload.version_lock:
        raise AppError(
            409,
            "VERSION_CONFLICT",
            "Draft was modified elsewhere. Refresh before saving.",
        )

    seen_ids: set[UUID] = set()
    primary_count = 0
    for idx, m in enumerate(payload.members):
        if m.elector_id in seen_ids:
            raise AppError(
                422,
                "DUPLICATE_FAMILY_MEMBER",
                "Duplicate voter selected in the same family survey.",
            )
        seen_ids.add(m.elector_id)
        if m.is_primary:
            primary_count += 1
    if primary_count > 1:
        raise AppError(422, "MULTIPLE_PRIMARY_VOTERS", "Only one primary voter may be selected.")

    primary_idx = (
        next(i for i, m in enumerate(payload.members) if m.is_primary) if primary_count == 1 else 0
    )
    if payload.members[primary_idx].consent_granted is not True:
        raise AppError(
            409,
            "PRIMARY_CONSENT_REQUIRED",
            "Explicit primary participant consent is required.",
        )

    consenting_members = [
        (i == primary_idx, m)
        for i, m in enumerate(payload.members)
        if i == primary_idx or m.consent_granted is True
    ]
    consenting_ids = {m.elector_id for _, m in consenting_members}

    for ans in payload.answers:
        if ans.elector_id is not None and ans.elector_id not in consenting_ids:
            raise AppError(
                422,
                "NON_CONSENTING_PARTICIPANT_ANSWER",
                "Cannot save questionnaire answers for a participant without explicit consent.",
            )

    electors = {
        e.id: e for e in db.scalars(select(BoothElector).where(BoothElector.id.in_(consenting_ids)))
    }
    if len(electors) != len(consenting_ids):
        raise AppError(404, "ELECTOR_NOT_FOUND", "One or more selected voters were not found.")

    for elector in electors.values():
        if elector.booth_id not in authorized_booths:
            raise AppError(
                403,
                "FORBIDDEN",
                f"Voter {elector.full_name} belongs to an unauthorised booth.",
            )

    submitted_conflicts = list(
        db.scalars(
            select(VisitElector.elector_id)
            .join(Visit, Visit.id == VisitElector.visit_id)
            .where(
                VisitElector.elector_id.in_(consenting_ids),
                VisitElector.consent_granted.is_(True),
                VisitElector.visit_id != visit.id,
                Visit.status == "submitted",
            )
        )
    )
    if submitted_conflicts:
        raise AppError(
            409,
            "ELECTOR_ALREADY_SUBMITTED",
            "One or more selected voters are already recorded in a submitted survey.",
        )

    # Validate questionnaire answers against visit.survey_version_id
    questions_map: dict[UUID, Question] = {}
    options_by_q: dict[UUID, set[UUID]] = {}
    if payload.answers:
        q_rows = list(
            db.scalars(
                select(Question)
                .where(Question.survey_version_id == visit.survey_version_id)
                .options(selectinload(Question.options))
            )
        )
        questions_map = {q.id: q for q in q_rows}
        options_by_q = {q.id: {o.id for o in q.options} for q in q_rows}
        seen_answer_keys: set[tuple[UUID, UUID | None]] = set()
        for ans in payload.answers:
            key = (ans.question_id, ans.elector_id)
            if key in seen_answer_keys:
                raise AppError(
                    422,
                    "DUPLICATE_QUESTION_ANSWER",
                    "Duplicate answer for the same question and participant.",
                )
            seen_answer_keys.add(key)
            q = questions_map.get(ans.question_id)
            if q is None:
                raise AppError(
                    422,
                    "INVALID_QUESTION",
                    "Question does not belong to this survey version.",
                )
            if ans.option_ids:
                valid_opts = options_by_q.get(q.id, set())
                if not set(ans.option_ids).issubset(valid_opts):
                    raise AppError(
                        422,
                        "INVALID_OPTION",
                        "Selected option does not belong to this question.",
                    )
                if q.question_type == "single_choice" and len(ans.option_ids) > 1:
                    raise AppError(
                        422,
                        "MULTIPLE_OPTIONS_NOT_ALLOWED",
                        "Single-choice question accepts at most one option.",
                    )

    now = datetime.now(UTC)
    visit.is_family_survey = True
    visit.shared_booth_issues_json = payload.shared_booth_issues.model_dump_json()
    visit.family_feedback_json = payload.family_feedback.model_dump_json()
    if (
        payload.respondent_name_consent
        and payload.respondent_name
        and payload.respondent_name.strip()
    ):
        visit.respondent_name = payload.respondent_name.strip()
        visit.respondent_name_consent_at = visit.respondent_name_consent_at or now
    else:
        visit.respondent_name = None
        visit.respondent_name_consent_at = None
    visit.last_saved_at = now
    visit.version_lock += 1

    db.execute(delete(VisitElector).where(VisitElector.visit_id == visit.id))
    db.execute(delete(Response).where(Response.visit_id == visit.id))
    db.flush()

    for is_primary, m in consenting_members:
        db.add(
            VisitElector(
                visit_id=visit.id,
                elector_id=m.elector_id,
                is_primary=is_primary,
                consent_granted=True,
                consented_at=m.consented_at or now,
                family_connection=(m.family_connection or ("Self" if is_primary else None)),
                colour_grade=m.colour_grade,
                personal_issue=(m.personal_issue.strip() if m.personal_issue else None),
                personal_issue_category=(
                    m.personal_issue_category.strip() if m.personal_issue_category else None
                ),
                follow_up_priority=(m.follow_up_priority.strip() if m.follow_up_priority else None),
                remarks=(m.remarks.strip() if m.remarks else None),
                response_status=(m.response_status.strip() if m.response_status else None),
            )
        )

    for ans in payload.answers:
        resp = Response(
            visit_id=visit.id,
            question_id=ans.question_id,
            elector_id=ans.elector_id,
            yes_no_value=ans.yes_no_value,
            numeric_value=ans.numeric_value,
            text_value=(ans.text_value.strip() if ans.text_value else None),
        )
        db.add(resp)
        db.flush()
        for oid in ans.option_ids:
            db.add(ResponseSelectedOption(response_id=resp.id, option_id=oid))

    if payload.submit:
        consent = db.scalar(
            select(ConsentDisposition).where(ConsentDisposition.assignment_id == assignment.id)
        )
        if consent is None or consent.outcome != "granted":
            raise AppError(409, "CONSENT_REQUIRED", "Granted consent is required to submit.")
        visit.status = "submitted"
        visit.submitted_at = now
        if idempotency_key:
            visit.idempotency_key = idempotency_key
        assignment.status = "completed"
        ref = db.get(HouseholdReference, visit.household_reference_id)
        if ref is not None:
            ref.status = "completed"
        record_audit_event(
            db,
            actor_user_id=field_worker_id,
            action="family_interview.submitted",
            target_type="visit",
            target_id=visit.id,
            outcome="success",
            request_id=request_id,
        )
    else:
        record_audit_event(
            db,
            actor_user_id=field_worker_id,
            action="family_interview.draft_saved",
            target_type="visit",
            target_id=visit.id,
            outcome="success",
            request_id=request_id,
        )

    db.commit()
    db.refresh(visit)
    return _build_family_detail(db, visit)


def list_my_family_surveys(
    db: Session,
    *,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
    status_filter: str | None = None,
    limit: int = 50,
) -> list[FamilySurveySummaryOut]:
    if not authorized_booths:
        return []
    stmt = (
        select(Visit, Assignment, Booth, HouseholdReference)
        .join(Assignment, Assignment.id == Visit.assignment_id)
        .join(Booth, Booth.id == Assignment.booth_id)
        .join(HouseholdReference, HouseholdReference.id == Visit.household_reference_id)
        .where(
            Visit.field_worker_id == field_worker_id,
            Visit.is_family_survey.is_(True),
            Assignment.booth_id.in_(authorized_booths),
        )
        .order_by(Visit.last_saved_at.desc())
        .limit(max(1, min(limit, 100)))
    )
    if status_filter in ("draft", "submitted"):
        stmt = stmt.where(Visit.status == status_filter)
    rows = db.execute(stmt).all()
    if not rows:
        return []

    visit_ids = [v.id for v, _, _, _ in rows]
    members_rows = db.execute(
        select(VisitElector, BoothElector)
        .join(BoothElector, BoothElector.id == VisitElector.elector_id)
        .where(VisitElector.visit_id.in_(visit_ids))
    ).all()
    counts: dict[UUID, int] = {}
    primaries: dict[UUID, tuple[str, int]] = {}
    for ve, be in members_rows:
        counts[ve.visit_id] = counts.get(ve.visit_id, 0) + 1
        if ve.is_primary or ve.visit_id not in primaries:
            primaries[ve.visit_id] = (
                format_voter_name(be.full_name) or be.full_name,
                be.serial_number,
            )

    out: list[FamilySurveySummaryOut] = []
    for visit, assignment, booth, ref in rows:
        pname, pserial = primaries.get(visit.id, (None, None))
        out.append(
            FamilySurveySummaryOut(
                visit_id=visit.id,
                reference_code=ref.reference_code,
                booth_id=booth.id,
                booth_code=booth.code,
                booth_short=format_short_booth_address(
                    booth_code=booth.code, booth_name=booth.display_name
                ),
                status=visit.status,  # type: ignore[arg-type]
                primary_voter_name=pname,
                primary_serial_number=pserial,
                member_count=counts.get(visit.id, 0),
                last_saved_at=visit.last_saved_at,
                submitted_at=visit.submitted_at,
            )
        )
    return out


def _format_shared_issues_text(raw: str | None) -> str:
    parsed = _parse_json_model(raw, SharedBoothIssuesIn)
    parts: list[str] = []
    if parsed.categories:
        parts.append(", ".join(parsed.categories))
    if parsed.notes and parsed.notes.strip():
        parts.append(parsed.notes.strip())
    return " | ".join(parts)


def _format_feedback_text(raw: str | None) -> str:
    parsed = _parse_json_model(raw, FamilyFeedbackIn)
    parts: list[str] = []
    if parsed.comments and parsed.comments.strip():
        parts.append(parsed.comments.strip())
    if parsed.suggestions and parsed.suggestions.strip():
        parts.append(f"Suggestions: {parsed.suggestions.strip()}")
    if parsed.follow_up_consent:
        parts.append("Follow-up consent: Yes")
    return " | ".join(parts)


def _format_colour_label(grade: str | None) -> str:
    mapping = {
        "green": "Green",
        "yellow": "Yellow",
        "red": "Red",
        "not_recorded": "Not Recorded",
    }
    return mapping.get((grade or "not_recorded").lower(), "Not Recorded")


def query_family_survey_report(
    db: Session,
    *,
    authorized_booth_ids: set[UUID],
    booth_id: UUID | None = None,
    booth_codes: list[str] | None = None,
    colour_grade: str | None = None,
    survey_date: date | None = None,
    field_worker_id: UUID | None = None,
    status: str | None = None,
) -> FamilySurveyReportOut:
    if not authorized_booth_ids:
        return FamilySurveyReportOut(total_rows=0, total_families=0, rows=[])

    if booth_id is not None and booth_id not in authorized_booth_ids:
        raise AppError(403, "FORBIDDEN", "Booth is outside your authorised scope.")

    primary_booth = aliased(Booth)
    member_booth = aliased(Booth)

    stmt = (
        select(
            VisitElector,
            Visit,
            Assignment,
            primary_booth,
            member_booth,
            BoothElector,
            User,
            ConsentDisposition,
        )
        .join(Visit, Visit.id == VisitElector.visit_id)
        .join(Assignment, Assignment.id == Visit.assignment_id)
        .join(primary_booth, primary_booth.id == Assignment.booth_id)
        .join(BoothElector, BoothElector.id == VisitElector.elector_id)
        .join(member_booth, member_booth.id == BoothElector.booth_id)
        .join(User, User.id == Visit.field_worker_id)
        .outerjoin(ConsentDisposition, ConsentDisposition.assignment_id == Assignment.id)
        .where(
            Visit.is_family_survey.is_(True),
            VisitElector.consent_granted.is_(True),
            Assignment.booth_id.in_(authorized_booth_ids),
            BoothElector.booth_id.in_(authorized_booth_ids),
        )
        .order_by(
            member_booth.code.asc(),
            func.coalesce(Visit.submitted_at, Visit.last_saved_at).asc(),
            VisitElector.is_primary.desc(),
            BoothElector.serial_number.asc(),
        )
    )

    if booth_id is not None:
        stmt = stmt.where(or_(Assignment.booth_id == booth_id, BoothElector.booth_id == booth_id))
    if booth_codes:
        stmt = stmt.where(
            or_(primary_booth.code.in_(booth_codes), member_booth.code.in_(booth_codes))
        )
    if colour_grade:
        stmt = stmt.where(VisitElector.colour_grade == colour_grade)
    if field_worker_id:
        stmt = stmt.where(Visit.field_worker_id == field_worker_id)
    if status in ("draft", "submitted"):
        stmt = stmt.where(Visit.status == status)
    if survey_date is not None:
        start_ist = datetime.combine(survey_date, time.min, tzinfo=_IST)
        end_ist = start_ist + timedelta(days=1)
        stmt = stmt.where(
            Visit.last_saved_at >= start_ist.astimezone(UTC),
            Visit.last_saved_at < end_ist.astimezone(UTC),
        )

    raw_rows = db.execute(stmt).all()
    if not raw_rows:
        return FamilySurveyReportOut(total_rows=0, total_families=0, rows=[])

    # Identify primary voter per visit and load questionnaire responses
    visit_ids = {v.id for _, v, _, _, _, _, _, _ in raw_rows}
    primary_map: dict[UUID, str] = {}
    for ve, be in db.execute(
        select(VisitElector, BoothElector)
        .join(BoothElector, BoothElector.id == VisitElector.elector_id)
        .where(
            VisitElector.visit_id.in_(visit_ids),
            VisitElector.is_primary.is_(True),
            VisitElector.consent_granted.is_(True),
        )
    ).all():
        primary_map[ve.visit_id] = format_voter_name(be.full_name) or be.full_name

    # Load saved Response rows for these visits (individual & household)
    answers_by_key: dict[tuple[UUID, UUID | None], list[str]] = {}
    pref_counts: dict[tuple[str, str], int] = {}
    visit_primary_booth_code = {
        visit.id: p_booth.code for _, visit, _, p_booth, _, _, _, _ in raw_rows
    }
    member_booth_by_visit_elector = {
        (visit.id, be.id): m_booth.code for _, visit, _, _, m_booth, be, _, _ in raw_rows
    }
    consented_elector_ids = {(visit.id, be.id) for _, visit, _, _, _, be, _, _ in raw_rows}
    resp_rows = db.execute(
        select(Response, Question)
        .join(Question, Question.id == Response.question_id)
        .where(Response.visit_id.in_(visit_ids))
        .options(selectinload(Response.selected_options))
        .order_by(Question.display_order.asc())
    ).all()
    if resp_rows:
        opt_ids = {so.option_id for r, _ in resp_rows for so in r.selected_options}
        opt_labels: dict[UUID, str] = {}
        if opt_ids:
            opt_labels = {
                o.id: o.option_label
                for o in db.scalars(select(QuestionOption).where(QuestionOption.id.in_(opt_ids)))
            }
        for r, q in resp_rows:
            val_parts: list[str] = []
            if r.selected_options:
                val_parts.append(
                    ", ".join(
                        opt_labels.get(so.option_id, str(so.option_id)) for so in r.selected_options
                    )
                )
            if r.yes_no_value is not None:
                val_parts.append("Yes" if r.yes_no_value else "No")
            if r.numeric_value is not None:
                val_parts.append(str(r.numeric_value))
            if r.text_value:
                val_parts.append(r.text_value)
            if val_parts:
                answers_by_key.setdefault((r.visit_id, r.elector_id), []).append(
                    f"{q.prompt_text}: {' / '.join(val_parts)}"
                )
            # Aggregate voting-preference single-choice answers by booth (suppressed if < 5)
            is_pref_question = q.question_key in (
                "first_priority",
                "first_priority_party",
                "voting_preference",
                "preferred_party",
                "party_preference",
            ) or ("priority" in q.question_key and q.question_type == "single_choice")
            if is_pref_question and r.selected_options:
                if (
                    r.elector_id is not None
                    and (r.visit_id, r.elector_id) not in consented_elector_ids
                ):
                    continue
                b_code = (
                    member_booth_by_visit_elector.get((r.visit_id, r.elector_id))
                    if r.elector_id is not None
                    else visit_primary_booth_code.get(r.visit_id)
                )
                if b_code:
                    for so in r.selected_options:
                        lbl = opt_labels.get(so.option_id)
                        if lbl:
                            pref_counts[(b_code, lbl)] = pref_counts.get((b_code, lbl), 0) + 1

    seen_visit_elector: set[tuple[UUID, UUID]] = set()
    report_rows: list[FamilySurveyReportRowOut] = []
    for ve, visit, _assignment, p_booth, m_booth, be, user, consent in raw_rows:
        if (visit.id, be.id) in seen_visit_elector:
            continue
        seen_visit_elector.add((visit.id, be.id))
        ts = (visit.submitted_at or visit.last_saved_at).astimezone(_IST)
        q_parts = list(answers_by_key.get((visit.id, be.id), []))
        if ve.is_primary:
            q_parts.extend(answers_by_key.get((visit.id, None), []))
        shared_issues_text = _format_shared_issues_text(visit.shared_booth_issues_json) or None
        feedback_text = _format_feedback_text(visit.family_feedback_json) or None
        report_rows.append(
            FamilySurveyReportRowOut(
                visit_id=visit.id,
                booth_id=p_booth.id,
                booth_code=p_booth.code,
                booth_short=format_short_booth_address(
                    booth_code=p_booth.code, booth_name=p_booth.display_name
                ),
                member_booth_id=m_booth.id,
                member_booth_code=m_booth.code,
                surveyor_id=user.id,
                surveyor_name=user.display_name,
                survey_date_ist=ts.date(),
                submission_status=visit.status,  # type: ignore[arg-type]
                primary_voter_name=primary_map.get(
                    visit.id, format_voter_name(be.full_name) or be.full_name
                ),
                voter_name=format_voter_name(be.full_name) or be.full_name,
                relative_name=format_voter_name(be.relative_name) if be.relative_name else None,
                relative_type=be.relative_type,
                serial_number=be.serial_number,
                family_connection=ve.family_connection,
                colour_grade=ve.colour_grade,  # type: ignore[arg-type]
                follow_up_priority=ve.follow_up_priority,
                personal_issue_category=ve.personal_issue_category,
                personal_issue=ve.personal_issue,
                response_status=ve.response_status,
                remarks=ve.remarks,
                questionnaire_answers=" | ".join(q_parts) if q_parts else None,
                shared_booth_issues=shared_issues_text,
                family_feedback=feedback_text,
                consent_status=consent.outcome if consent else "granted",
            )
        )

    preference_summary = [
        BoothPreferenceSummaryRowOut(
            booth_code=b_code,
            response_option=opt_lbl,
            response_count=cnt,
        )
        for (b_code, opt_lbl), cnt in sorted(pref_counts.items())
        if cnt >= 5
    ]

    return FamilySurveyReportOut(
        total_rows=len(report_rows),
        total_families=len(visit_ids),
        rows=report_rows,
        preference_summary=preference_summary,
    )


def build_family_surveys_excel(report: FamilySurveyReportOut) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Family Survey Register"
    ws.freeze_panes = "A2"

    headers = [
        "Booth",
        "SerialNumber",
        "Name",
        "Relative Name",
        "Relative Type",
        "Color",
        "PersonalIssue",
        "CommonIssue",
        "Feedback",
    ]
    ws.append(headers)
    header_fill = PatternFill(start_color="0F2744", end_color="0F2744", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    for row in report.rows:
        ws.append(
            [
                safe_excel_cell(row.member_booth_code),
                int(row.serial_number),
                safe_excel_cell(row.voter_name),
                safe_excel_cell(row.relative_name or ""),
                safe_excel_cell(row.relative_type or ""),
                safe_excel_cell(_format_colour_label(row.colour_grade)),
                safe_excel_cell(row.personal_issue or ""),
                safe_excel_cell(row.shared_booth_issues or ""),
                safe_excel_cell(row.family_feedback or ""),
            ]
        )

    wrap_cols = {7, 8, 9}
    for r_idx in range(2, len(report.rows) + 2):
        for c_idx in wrap_cols:
            ws.cell(row=r_idx, column=c_idx).alignment = Alignment(
                horizontal="left", vertical="top", wrap_text=True
            )

    last_row = max(len(report.rows) + 1, 2)
    ws.auto_filter.ref = f"A1:I{last_row}"
    if report.rows:
        tbl = Table(displayName="FamilySurveyRegister", ref=f"A1:I{len(report.rows) + 1}")
        tbl.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        ws.add_table(tbl)

    col_widths = {1: 14, 2: 14, 3: 26, 4: 24, 5: 15, 6: 14, 7: 34, 8: 34, 9: 34}
    for col_idx, width in col_widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    if report.preference_summary:
        ws_pref = wb.create_sheet(title="Booth Preference Summary")
        ws_pref.freeze_panes = "A2"
        pref_headers = ["Booth", "Response option", "Response count"]
        ws_pref.append(pref_headers)
        for col_idx in range(1, len(pref_headers) + 1):
            cell = ws_pref.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="left", vertical="center")
        for pref in report.preference_summary:
            ws_pref.append(
                [
                    safe_excel_cell(pref.booth_code),
                    safe_excel_cell(pref.response_option),
                    int(pref.response_count),
                ]
            )
        ws_pref.auto_filter.ref = f"A1:C{len(report.preference_summary) + 1}"
        ws_pref.column_dimensions["A"].width = 16
        ws_pref.column_dimensions["B"].width = 30
        ws_pref.column_dimensions["C"].width = 18

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
