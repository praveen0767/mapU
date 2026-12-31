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
from mapu_api.modules.organisation.models import AuditEvent, Booth, User
from mapu_api.modules.questionnaires.models import Question, QuestionOption, SurveyVersion
from mapu_api.modules.reports.daily_export import safe_excel_cell
from mapu_api.modules.surveys.family_schemas import (
    BoothPreferenceSummaryRowOut,
    ColourGrade,
    DataQualitySummaryOut,
    ElectorSearchItemOut,
    FamilyAnswerOut,
    FamilyFeedbackIn,
    FamilyMemberOut,
    FamilyMembersSaveRequest,
    FamilySurveyDetailOut,
    FamilySurveyReportOut,
    FamilySurveyReportRowOut,
    FamilySurveySummaryOut,
    HouseholdAuditRowOut,
    HouseholdMatchType,
    HouseholdSuggestionOut,
    SharedBoothIssuesIn,
)
from mapu_api.modules.surveys.models import (
    ElectorRelationshipVerification,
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
        relative_type=be.relative_type,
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
    declined_member_ids = [
        m.elector_id
        for i, m in enumerate(payload.members)
        if i != primary_idx and m.consent_granted is not True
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
        for declined_eid in declined_member_ids:
            record_audit_event(
                db,
                actor_user_id=field_worker_id,
                action="family_member.consent_declined",
                target_type="visit",
                target_id=visit.id,
                outcome="declined",
                request_id=request_id,
            )
            record_audit_event(
                db,
                actor_user_id=field_worker_id,
                action="elector.consent_declined",
                target_type="booth_elector",
                target_id=declined_eid,
                outcome="declined",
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


def _exact_house_key(value: str | None) -> str:
    """Preserve exact house-number text (including leading zeros like 03 vs 3) while trimming whitespace."""
    if not value:
        return ""
    return " ".join(str(value).strip().split()).casefold()


def _extract_issue_text(
    *,
    personal_issue: str | None,
    personal_issue_category: str | None,
    q_issues: list[str],
    shared_issues: str | None = None,
) -> str | None:
    parts: list[str] = []
    if personal_issue_category and personal_issue_category.strip():
        parts.append(personal_issue_category.strip())
    if personal_issue and personal_issue.strip():
        parts.append(personal_issue.strip())
    for qi in q_issues:
        if qi and qi.strip() and qi.strip() not in parts:
            parts.append(qi.strip())
    if shared_issues and shared_issues.strip() and shared_issues.strip() not in parts:
        parts.append(shared_issues.strip())
    return "; ".join(parts) if parts else None


def _extract_first_priority_text(
    q_first_priority: str | None,
    follow_up_priority: str | None,
) -> str | None:
    if q_first_priority and q_first_priority.strip():
        return q_first_priority.strip()
    if follow_up_priority and follow_up_priority.strip():
        cleaned = follow_up_priority.strip()
        if cleaned.casefold() != "not specified":
            return cleaned
    return None


def _count_consent_excluded(
    db: Session,
    *,
    authorized_booth_ids: set[UUID],
    booth_id: UUID | None = None,
    booth_codes: list[str] | None = None,
    survey_date: date | None = None,
    field_worker_id: UUID | None = None,
    status: str | None = None,
) -> int:
    scoped_booths = {booth_id} if booth_id is not None else set(authorized_booth_ids)
    if booth_codes:
        code_booths = set(db.scalars(select(Booth.id).where(Booth.code.in_(booth_codes))))
        scoped_booths = scoped_booths & code_booths
    if not scoped_booths:
        return 0

    start_utc = end_utc = None
    if survey_date is not None:
        start_ist = datetime.combine(survey_date, time.min, tzinfo=_IST)
        start_utc = start_ist.astimezone(UTC)
        end_utc = (start_ist + timedelta(days=1)).astimezone(UTC)

    # 1. Any VisitElector rows with consent_granted=False on scoped family visits
    ve_stmt = (
        select(func.count(func.distinct(VisitElector.id)))
        .select_from(VisitElector)
        .join(Visit, Visit.id == VisitElector.visit_id)
        .join(Assignment, Assignment.id == Visit.assignment_id)
        .where(
            Visit.is_family_survey.is_(True),
            VisitElector.consent_granted.is_(False),
            Assignment.booth_id.in_(scoped_booths),
        )
    )
    if field_worker_id:
        ve_stmt = ve_stmt.where(Visit.field_worker_id == field_worker_id)
    if status in ("draft", "submitted"):
        ve_stmt = ve_stmt.where(Visit.status == status)
    if start_utc is not None and end_utc is not None:
        ve_stmt = ve_stmt.where(Visit.last_saved_at >= start_utc, Visit.last_saved_at < end_utc)
    ve_declined = int(db.scalar(ve_stmt) or 0)

    # 2. Declined family members recorded via non-identifying AuditEvent on scoped visits
    ae_member_stmt = (
        select(func.count(func.distinct(AuditEvent.id)))
        .select_from(AuditEvent)
        .join(Visit, Visit.id == AuditEvent.target_id)
        .join(Assignment, Assignment.id == Visit.assignment_id)
        .where(
            AuditEvent.action == "family_member.consent_declined",
            AuditEvent.target_type == "visit",
            Visit.is_family_survey.is_(True),
            Assignment.booth_id.in_(scoped_booths),
        )
    )
    if field_worker_id:
        ae_member_stmt = ae_member_stmt.where(Visit.field_worker_id == field_worker_id)
    if status in ("draft", "submitted"):
        ae_member_stmt = ae_member_stmt.where(Visit.status == status)
    if start_utc is not None and end_utc is not None:
        ae_member_stmt = ae_member_stmt.where(
            Visit.last_saved_at >= start_utc, Visit.last_saved_at < end_utc
        )
    ae_member_declined = int(db.scalar(ae_member_stmt) or 0)

    # 3. Declined primary family interview starts (start_family_interview with consent_granted=False)
    ae_start_stmt = (
        select(func.count(func.distinct(AuditEvent.id)))
        .select_from(AuditEvent)
        .where(
            AuditEvent.action == "family_interview.consent_declined",
            AuditEvent.target_type == "booth",
            AuditEvent.target_id.in_(scoped_booths),
        )
    )
    if field_worker_id:
        ae_start_stmt = ae_start_stmt.where(AuditEvent.actor_user_id == field_worker_id)
    if start_utc is not None and end_utc is not None:
        ae_start_stmt = ae_start_stmt.where(
            AuditEvent.occurred_at >= start_utc, AuditEvent.occurred_at < end_utc
        )
    ae_start_declined = int(db.scalar(ae_start_stmt) or 0)

    # 4. Declined ConsentDispositions on scoped assignments
    cd_stmt = (
        select(func.count(func.distinct(ConsentDisposition.id)))
        .select_from(ConsentDisposition)
        .join(Assignment, Assignment.id == ConsentDisposition.assignment_id)
        .where(
            ConsentDisposition.outcome == "declined",
            Assignment.booth_id.in_(scoped_booths),
        )
    )
    if field_worker_id:
        cd_stmt = cd_stmt.where(Assignment.field_worker_id == field_worker_id)
    if start_utc is not None and end_utc is not None:
        cd_stmt = cd_stmt.where(
            ConsentDisposition.recorded_at >= start_utc, ConsentDisposition.recorded_at < end_utc
        )
    cd_declined = int(db.scalar(cd_stmt) or 0)

    return ve_declined + ae_member_declined + ae_start_declined + cd_declined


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
            func.coalesce(Visit.submitted_at, Visit.last_saved_at).desc(),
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

    consent_excluded_count = _count_consent_excluded(
        db,
        authorized_booth_ids=authorized_booth_ids,
        booth_id=booth_id,
        booth_codes=booth_codes,
        survey_date=survey_date,
        field_worker_id=field_worker_id,
        status=status,
    )

    raw_rows = db.execute(stmt).all()
    if not raw_rows:
        return FamilySurveyReportOut(
            total_rows=0,
            total_families=0,
            rows=[],
            data_quality=DataQualitySummaryOut(consent_excluded_records=consent_excluded_count),
        )

    visit_ids = {v.id for _, v, _, _, _, _, _, _ in raw_rows}

    primary_map: dict[UUID, tuple[UUID, str, int]] = {}
    for ve, be in db.execute(
        select(VisitElector, BoothElector)
        .join(BoothElector, BoothElector.id == VisitElector.elector_id)
        .where(
            VisitElector.visit_id.in_(visit_ids),
            VisitElector.is_primary.is_(True),
            VisitElector.consent_granted.is_(True),
        )
    ).all():
        primary_map[ve.visit_id] = (
            be.id,
            format_voter_name(be.full_name) or be.full_name,
            be.serial_number,
        )

    answers_by_key: dict[tuple[UUID, UUID | None], list[str]] = {}
    first_priority_by_key: dict[tuple[UUID, UUID | None], str] = {}
    issue_q_by_key: dict[tuple[UUID, UUID | None], list[str]] = {}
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
            if r.text_value and r.text_value.strip():
                val_parts.append(r.text_value.strip())
            if val_parts:
                joined_val = " / ".join(val_parts)
                answers_by_key.setdefault((r.visit_id, r.elector_id), []).append(
                    f"{q.prompt_text}: {joined_val}"
                )
                if q.question_key == "first_priority_issue":
                    first_priority_by_key[(r.visit_id, r.elector_id)] = joined_val
                elif q.question_key == "major_community_issues":
                    issue_q_by_key.setdefault((r.visit_id, r.elector_id), []).append(joined_val)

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

    direct_by_elector: dict[
        UUID, tuple[datetime, FamilySurveyReportRowOut, HouseholdAuditRowOut]
    ] = {}
    visit_household_response: dict[UUID, tuple[ColourGrade, str | None, str | None]] = {}
    for ve, visit, _assignment, _p_booth, _m_booth, be, _user, _consent in raw_rows:
        fp = _extract_first_priority_text(
            first_priority_by_key.get((visit.id, be.id))
            or first_priority_by_key.get((visit.id, None)),
            ve.follow_up_priority,
        )
        shared_issues_val = _format_shared_issues_text(visit.shared_booth_issues_json) or None
        iss = _extract_issue_text(
            personal_issue=ve.personal_issue,
            personal_issue_category=ve.personal_issue_category,
            q_issues=issue_q_by_key.get((visit.id, be.id), [])
            + issue_q_by_key.get((visit.id, None), []),
            shared_issues=shared_issues_val,
        )
        if visit.id not in visit_household_response or ve.is_primary:
            visit_household_response[visit.id] = (
                ve.colour_grade,  # type: ignore[arg-type]
                fp,
                iss,
            )

    refs_per_booth_house: dict[tuple[UUID, str], set[UUID]] = {}
    for _ve, visit, _assignment, _p_booth, m_booth, be, _user, _consent in raw_rows:
        nh = _exact_house_key(be.house_no)
        if nh:
            refs_per_booth_house.setdefault((m_booth.id, nh), set()).add(
                visit.household_reference_id
            )

    for ve, visit, _assignment, p_booth, m_booth, be, user, consent in raw_rows:
        if consent is not None and consent.outcome == "declined":
            consent_excluded_count += 1
            continue
        ts_dt = visit.submitted_at or visit.last_saved_at
        ts = ts_dt.astimezone(_IST)
        q_parts = list(answers_by_key.get((visit.id, be.id), []))
        if ve.is_primary:
            q_parts.extend(answers_by_key.get((visit.id, None), []))
        shared_issues_text = _format_shared_issues_text(visit.shared_booth_issues_json) or None
        feedback_text = _format_feedback_text(visit.family_feedback_json) or None

        hh_colour, hh_fp, hh_iss = visit_household_response.get(
            visit.id, ("not_recorded", None, None)
        )
        row_colour: ColourGrade = (
            ve.colour_grade  # type: ignore[assignment]
            if ve.colour_grade != "not_recorded"
            else hh_colour
        )
        row_fp = (
            _extract_first_priority_text(
                first_priority_by_key.get((visit.id, be.id))
                or first_priority_by_key.get((visit.id, None)),
                ve.follow_up_priority,
            )
            or hh_fp
        )
        row_iss = (
            _extract_issue_text(
                personal_issue=ve.personal_issue,
                personal_issue_category=ve.personal_issue_category,
                q_issues=issue_q_by_key.get((visit.id, be.id), [])
                + issue_q_by_key.get((visit.id, None), []),
                shared_issues=shared_issues_text,
            )
            or hh_iss
        )
        p_id, p_name, p_serial = primary_map.get(
            visit.id,
            (be.id, format_voter_name(be.full_name) or be.full_name, be.serial_number),
        )
        v_name = format_voter_name(be.full_name) or be.full_name

        existing_direct = direct_by_elector.get(be.id)
        if existing_direct is not None and existing_direct[0] >= ts_dt:
            continue

        row_obj = FamilySurveyReportRowOut(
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
            primary_voter_name=p_name,
            voter_name=v_name,
            house_no=be.house_no,
            relative_name=format_voter_name(be.relative_name) if be.relative_name else None,
            relative_type=be.relative_type,
            serial_number=be.serial_number,
            family_connection=ve.family_connection,
            colour_grade=row_colour,
            first_priority=row_fp,
            issue_reported=row_iss,
            follow_up_priority=ve.follow_up_priority,
            personal_issue_category=ve.personal_issue_category,
            personal_issue=ve.personal_issue,
            response_status=ve.response_status,
            remarks=ve.remarks,
            questionnaire_answers=" | ".join(q_parts) if q_parts else None,
            shared_booth_issues=shared_issues_text,
            family_feedback=feedback_text,
            consent_status=consent.outcome if consent else "granted",
            is_propagated=False,
            response_source="Original Interview",
            source_visit_id=visit.id,
            interviewed_voter_id=p_id,
            interviewed_voter_name=p_name,
            interviewed_voter_serial=p_serial,
            household_reference_id=visit.household_reference_id,
            mapping_verification_status="interviewed",
        )
        audit_obj = HouseholdAuditRowOut(
            booth_code=m_booth.code,
            house_no=be.house_no,
            household_reference_id=visit.household_reference_id,
            voter_name=v_name,
            serial_number=be.serial_number,
            relationship=ve.family_connection or ("Primary" if ve.is_primary else "Member"),
            interviewed_member=f"{p_name} (#{p_serial})",
            source_visit_id=visit.id,
            response_source="Original Interview",
            propagation_status="Original",
            mapping_verification_status="interviewed",
            exported_member_id=be.id,
            interviewed_voter_id=p_id,
            interviewed_voter_serial=p_serial,
        )
        direct_by_elector[be.id] = (ts_dt, row_obj, audit_obj)

    interviewed_ids = set(direct_by_elector.keys())
    propagated_rows: dict[UUID, tuple[FamilySurveyReportRowOut, HouseholdAuditRowOut]] = {}
    ambiguous_houses: set[tuple[UUID, str]] = {
        k for k, refs in refs_per_booth_house.items() if len(refs) > 1
    }

    if interviewed_ids:
        verifs = list(
            db.scalars(
                select(ElectorRelationshipVerification).where(
                    ElectorRelationshipVerification.verification_status.in_(
                        ("confirmed", "corrected")
                    ),
                    or_(
                        ElectorRelationshipVerification.person_a_elector_id.in_(interviewed_ids),
                        ElectorRelationshipVerification.person_b_elector_id.in_(interviewed_ids),
                    ),
                )
            )
        )
        valid_verifs = [
            v
            for v in verifs
            if (v.confirmed_relationship or v.proposed_relationship)
            not in ("unrelated_household_member", "not_sure")
        ]
        adj: dict[UUID, list[tuple[UUID, ElectorRelationshipVerification]]] = {}
        all_verif_elector_ids: set[UUID] = set()
        for v in valid_verifs:
            adj.setdefault(v.person_a_elector_id, []).append((v.person_b_elector_id, v))
            adj.setdefault(v.person_b_elector_id, []).append((v.person_a_elector_id, v))
            all_verif_elector_ids.add(v.person_a_elector_id)
            all_verif_elector_ids.add(v.person_b_elector_id)

        candidate_ids = all_verif_elector_ids - interviewed_ids
        if candidate_ids:
            cand_electors = {
                be.id: (be, booth)
                for be, booth in db.execute(
                    select(BoothElector, Booth)
                    .join(Booth, Booth.id == BoothElector.booth_id)
                    .where(
                        BoothElector.id.in_(candidate_ids),
                        BoothElector.booth_id.in_(authorized_booth_ids),
                    )
                ).all()
            }
            declined_cand_ids = set(
                db.scalars(
                    select(VisitElector.elector_id).where(
                        VisitElector.elector_id.in_(candidate_ids),
                        VisitElector.consent_granted.is_(False),
                    )
                )
            )
            declined_assign_ids = set(
                db.scalars(
                    select(Assignment.elector_id)
                    .join(ConsentDisposition, ConsentDisposition.assignment_id == Assignment.id)
                    .where(
                        Assignment.elector_id.in_(candidate_ids),
                        ConsentDisposition.outcome == "declined",
                    )
                )
            )
            excluded_cands = declined_cand_ids | declined_assign_ids
            consent_excluded_count += len(excluded_cands)

            ordered_sources = sorted(
                direct_by_elector.items(),
                key=lambda item: item[1][0],
                reverse=True,
            )
            for src_id, (_src_ts, src_row, _src_audit) in ordered_sources:
                src_norm_house = _exact_house_key(src_row.house_no)
                visited_comp: set[UUID] = {src_id}
                queue: list[tuple[UUID, str | None, str | None]] = [(src_id, None, None)]
                while queue:
                    curr, _rel, _vstat = queue.pop(0)
                    for nbr, v_rec in adj.get(curr, []):
                        if nbr in visited_comp:
                            continue
                        visited_comp.add(nbr)
                        rel_label = v_rec.confirmed_relationship or v_rec.proposed_relationship
                        queue.append((nbr, rel_label, v_rec.verification_status))

                        if (
                            nbr in interviewed_ids
                            or nbr in propagated_rows
                            or nbr in excluded_cands
                        ):
                            continue
                        be_tuple = cand_electors.get(nbr)
                        if be_tuple is None:
                            continue
                        cand_be, cand_booth = be_tuple
                        cand_norm_house = _exact_house_key(cand_be.house_no)

                        if cand_booth.id != src_row.member_booth_id:
                            continue
                        if src_norm_house and cand_norm_house != src_norm_house:
                            continue
                        if (cand_booth.id, cand_norm_house) in ambiguous_houses:
                            continue

                        v_name = format_voter_name(cand_be.full_name) or cand_be.full_name
                        prop_row = FamilySurveyReportRowOut(
                            visit_id=src_row.visit_id,
                            booth_id=src_row.booth_id,
                            booth_code=src_row.booth_code,
                            booth_short=src_row.booth_short,
                            member_booth_id=cand_booth.id,
                            member_booth_code=cand_booth.code,
                            surveyor_id=src_row.surveyor_id,
                            surveyor_name=src_row.surveyor_name,
                            survey_date_ist=src_row.survey_date_ist,
                            submission_status=src_row.submission_status,
                            primary_voter_name=src_row.primary_voter_name,
                            voter_name=v_name,
                            house_no=cand_be.house_no,
                            relative_name=(
                                format_voter_name(cand_be.relative_name)
                                if cand_be.relative_name
                                else None
                            ),
                            relative_type=cand_be.relative_type,
                            serial_number=cand_be.serial_number,
                            family_connection=rel_label,
                            colour_grade=src_row.colour_grade,
                            first_priority=src_row.first_priority,
                            issue_reported=src_row.issue_reported,
                            follow_up_priority=src_row.follow_up_priority,
                            personal_issue_category=src_row.personal_issue_category,
                            personal_issue=src_row.personal_issue,
                            response_status=src_row.response_status,
                            remarks=src_row.remarks,
                            questionnaire_answers=src_row.questionnaire_answers,
                            shared_booth_issues=src_row.shared_booth_issues,
                            family_feedback=src_row.family_feedback,
                            consent_status="household_propagated",
                            is_propagated=True,
                            response_source="Propagated Household Response",
                            source_visit_id=src_row.source_visit_id,
                            interviewed_voter_id=src_id,
                            interviewed_voter_name=src_row.voter_name,
                            interviewed_voter_serial=src_row.serial_number,
                            household_reference_id=src_row.household_reference_id,
                            mapping_verification_status=v_rec.verification_status,
                        )
                        prop_audit = HouseholdAuditRowOut(
                            booth_code=cand_booth.code,
                            house_no=cand_be.house_no,
                            household_reference_id=src_row.household_reference_id,
                            voter_name=v_name,
                            serial_number=cand_be.serial_number,
                            relationship=rel_label,
                            interviewed_member=f"{src_row.voter_name} (#{src_row.serial_number})",
                            source_visit_id=src_row.source_visit_id,
                            response_source="Propagated Household Response",
                            propagation_status="Propagated",
                            mapping_verification_status=v_rec.verification_status,
                            exported_member_id=cand_be.id,
                            interviewed_voter_id=src_id,
                            interviewed_voter_serial=src_row.serial_number,
                        )
                        propagated_rows[cand_be.id] = (prop_row, prop_audit)

    # Step 2: Automatic House-Number Propagation within the same (booth_id, house_no)
    if direct_by_elector:
        ordered_house_sources = sorted(
            direct_by_elector.items(),
            key=lambda item: item[1][0],
            reverse=True,
        )
        source_booth_ids: set[UUID] = set()
        source_norm_houses: set[str] = set()
        for _src_id, (_src_ts, src_row, _src_audit) in ordered_house_sources:
            nh = _exact_house_key(src_row.house_no)
            if nh and (src_row.member_booth_id, nh) not in ambiguous_houses:
                source_booth_ids.add(src_row.member_booth_id)
                source_norm_houses.add(nh)

        if source_booth_ids and source_norm_houses:
            house_elector_rows = db.execute(
                select(BoothElector, Booth)
                .join(Booth, Booth.id == BoothElector.booth_id)
                .where(
                    BoothElector.booth_id.in_(source_booth_ids),
                    BoothElector.booth_id.in_(authorized_booth_ids),
                    BoothElector.house_no.is_not(None),
                    BoothElector.house_no != "",
                )
            ).all()

            by_booth_house: dict[tuple[UUID, str], list[tuple[BoothElector, Booth]]] = {}
            house_cand_ids: set[UUID] = set()
            for h_be, h_booth in house_elector_rows:
                h_norm = _exact_house_key(h_be.house_no)
                if (
                    h_norm in source_norm_houses
                    and h_be.id not in interviewed_ids
                    and h_be.id not in propagated_rows
                ):
                    by_booth_house.setdefault((h_booth.id, h_norm), []).append((h_be, h_booth))
                    house_cand_ids.add(h_be.id)

            house_excluded: set[UUID] = set()
            if house_cand_ids:
                house_excluded |= set(
                    db.scalars(
                        select(VisitElector.elector_id).where(
                            VisitElector.elector_id.in_(house_cand_ids),
                            VisitElector.consent_granted.is_(False),
                        )
                    )
                )
                house_excluded |= set(
                    db.scalars(
                        select(Assignment.elector_id)
                        .join(ConsentDisposition, ConsentDisposition.assignment_id == Assignment.id)
                        .where(
                            Assignment.elector_id.in_(house_cand_ids),
                            ConsentDisposition.outcome == "declined",
                        )
                    )
                )
                house_excluded |= {
                    eid
                    for eid in db.scalars(
                        select(AuditEvent.target_id).where(
                            AuditEvent.action == "elector.consent_declined",
                            AuditEvent.target_type == "booth_elector",
                            AuditEvent.target_id.in_(house_cand_ids),
                        )
                    )
                    if eid is not None
                }

            for src_id, (_src_ts, src_row, _src_audit) in ordered_house_sources:
                src_norm_house = _exact_house_key(src_row.house_no)
                if (
                    not src_norm_house
                    or (src_row.member_booth_id, src_norm_house) in ambiguous_houses
                ):
                    continue
                for cand_be, cand_booth in by_booth_house.get(
                    (src_row.member_booth_id, src_norm_house), []
                ):
                    if (
                        cand_be.id in interviewed_ids
                        or cand_be.id in propagated_rows
                        or cand_be.id in house_excluded
                    ):
                        continue
                    v_name = format_voter_name(cand_be.full_name) or cand_be.full_name
                    rel_lbl = cand_be.relative_type or "Same House"
                    prop_row = FamilySurveyReportRowOut(
                        visit_id=src_row.visit_id,
                        booth_id=src_row.booth_id,
                        booth_code=src_row.booth_code,
                        booth_short=src_row.booth_short,
                        member_booth_id=cand_booth.id,
                        member_booth_code=cand_booth.code,
                        surveyor_id=src_row.surveyor_id,
                        surveyor_name=src_row.surveyor_name,
                        survey_date_ist=src_row.survey_date_ist,
                        submission_status=src_row.submission_status,
                        primary_voter_name=src_row.primary_voter_name,
                        voter_name=v_name,
                        house_no=cand_be.house_no,
                        relative_name=(
                            format_voter_name(cand_be.relative_name)
                            if cand_be.relative_name
                            else None
                        ),
                        relative_type=cand_be.relative_type,
                        serial_number=cand_be.serial_number,
                        family_connection=rel_lbl,
                        colour_grade=src_row.colour_grade,
                        first_priority=src_row.first_priority,
                        issue_reported=src_row.issue_reported,
                        follow_up_priority=src_row.follow_up_priority,
                        personal_issue_category=src_row.personal_issue_category,
                        personal_issue=src_row.personal_issue,
                        response_status=src_row.response_status,
                        remarks=src_row.remarks,
                        questionnaire_answers=src_row.questionnaire_answers,
                        shared_booth_issues=src_row.shared_booth_issues,
                        family_feedback=src_row.family_feedback,
                        consent_status="household_propagated",
                        is_propagated=True,
                        response_source="Propagated Household Response (House No.)",
                        source_visit_id=src_row.source_visit_id,
                        interviewed_voter_id=src_id,
                        interviewed_voter_name=src_row.voter_name,
                        interviewed_voter_serial=src_row.serial_number,
                        household_reference_id=src_row.household_reference_id,
                        mapping_verification_status="house_no_auto",
                    )
                    prop_audit = HouseholdAuditRowOut(
                        booth_code=cand_booth.code,
                        house_no=cand_be.house_no,
                        household_reference_id=src_row.household_reference_id,
                        voter_name=v_name,
                        serial_number=cand_be.serial_number,
                        relationship=rel_lbl,
                        interviewed_member=f"{src_row.voter_name} (#{src_row.serial_number})",
                        source_visit_id=src_row.source_visit_id,
                        response_source="Propagated Household Response (House No.)",
                        propagation_status="Propagated",
                        mapping_verification_status="house_no_auto",
                        exported_member_id=cand_be.id,
                        interviewed_voter_id=src_id,
                        interviewed_voter_serial=src_row.serial_number,
                    )
                    propagated_rows[cand_be.id] = (prop_row, prop_audit)

    all_rows: list[FamilySurveyReportRowOut] = [
        *[item[1] for item in direct_by_elector.values()],
        *[item[0] for item in propagated_rows.values()],
    ]
    all_audit: list[HouseholdAuditRowOut] = [
        *[item[2] for item in direct_by_elector.values()],
        *[item[1] for item in propagated_rows.values()],
    ]

    all_rows.sort(
        key=lambda r: (
            r.member_booth_code,
            _exact_house_key(r.house_no) or "~",
            r.serial_number,
        )
    )
    all_audit.sort(
        key=lambda a: (
            a.booth_code,
            _exact_house_key(a.house_no) or "~",
            a.serial_number,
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

    unique_households = {
        r.household_reference_id for r in all_rows if r.household_reference_id is not None
    }
    data_quality = DataQualitySummaryOut(
        total_submitted_interviews=len(visit_ids),
        total_unique_households_interviewed=len(unique_households),
        total_voter_rows_exported=len(all_rows),
        total_household_propagated_rows=len(propagated_rows),
        missing_colour_responses=sum(1 for r in all_rows if r.colour_grade == "not_recorded"),
        missing_first_priority_responses=sum(1 for r in all_rows if not r.first_priority),
        missing_issue_responses=sum(1 for r in all_rows if not r.issue_reported),
        unmapped_voters=sum(1 for r in all_rows if not _exact_house_key(r.house_no)),
        ambiguous_household_mappings=len(ambiguous_houses),
        consent_excluded_records=consent_excluded_count,
    )

    return FamilySurveyReportOut(
        total_rows=len(all_rows),
        total_families=len(visit_ids),
        rows=all_rows,
        audit_rows=all_audit,
        data_quality=data_quality,
        preference_summary=preference_summary,
    )


def build_family_surveys_excel(report: FamilySurveyReportOut) -> bytes:
    wb = Workbook()
    header_fill = PatternFill(start_color="0F2744", end_color="0F2744", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    ws = wb.active
    ws.title = "Daily Family Survey"
    ws.freeze_panes = "A2"

    headers = [
        "Serial Number",
        "Booth Number",
        "House Number",
        "Voter Name",
        "Colour",
        "First Priority",
        "Issue Reported",
    ]
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    for row in report.rows:
        ws.append(
            [
                int(row.serial_number),
                safe_excel_cell(row.member_booth_code),
                safe_excel_cell(row.house_no or "Not Recorded"),
                safe_excel_cell(row.voter_name),
                safe_excel_cell(_format_colour_label(row.colour_grade)),
                safe_excel_cell(row.first_priority or "Not Recorded"),
                safe_excel_cell(row.issue_reported or "Not Recorded"),
            ]
        )

    for r_idx in range(2, len(report.rows) + 2):
        for c_idx in (6, 7):
            ws.cell(row=r_idx, column=c_idx).alignment = Alignment(
                horizontal="left", vertical="top", wrap_text=True
            )

    last_row = max(len(report.rows) + 1, 2)
    ws.auto_filter.ref = f"A1:G{last_row}"
    if report.rows:
        tbl = Table(displayName="DailyFamilySurvey", ref=f"A1:G{len(report.rows) + 1}")
        tbl.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        ws.add_table(tbl)

    for col_idx, width in {1: 14, 2: 16, 3: 16, 4: 26, 5: 14, 6: 28, 7: 36}.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    ws_audit = wb.create_sheet(title="Household Mapping Audit")
    ws_audit.freeze_panes = "A2"
    audit_headers = [
        "Booth",
        "House Number",
        "Household Reference ID",
        "Voter Name",
        "Serial Number",
        "Relationship",
        "Interviewed Member",
        "Source Visit ID",
        "Response Source",
        "Propagated / Original",
        "Mapping Verification Status",
    ]
    ws_audit.append(audit_headers)
    for col_idx in range(1, len(audit_headers) + 1):
        cell = ws_audit.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    for a in report.audit_rows:
        ws_audit.append(
            [
                safe_excel_cell(a.booth_code),
                safe_excel_cell(a.house_no or "Not Recorded"),
                safe_excel_cell(str(a.household_reference_id or "")),
                safe_excel_cell(a.voter_name),
                int(a.serial_number),
                safe_excel_cell(a.relationship or ""),
                safe_excel_cell(a.interviewed_member),
                safe_excel_cell(str(a.source_visit_id or "")),
                safe_excel_cell(a.response_source),
                safe_excel_cell(a.propagation_status),
                safe_excel_cell(a.mapping_verification_status),
            ]
        )

    ws_audit.auto_filter.ref = f"A1:K{max(len(report.audit_rows) + 1, 2)}"
    for col_idx in range(1, len(audit_headers) + 1):
        ws_audit.column_dimensions[get_column_letter(col_idx)].width = 22

    ws_dq = wb.create_sheet(title="Data Quality")
    ws_dq.freeze_panes = "A2"
    ws_dq.append(["Metric", "Value"])
    for col_idx in (1, 2):
        cell = ws_dq.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
    dq = report.data_quality
    dq_rows = [
        ("Total submitted interviews", dq.total_submitted_interviews),
        ("Total unique households interviewed", dq.total_unique_households_interviewed),
        ("Total voter rows exported", dq.total_voter_rows_exported),
        ("Total household-propagated rows", dq.total_household_propagated_rows),
        ("Missing colour responses", dq.missing_colour_responses),
        ("Missing first-priority responses", dq.missing_first_priority_responses),
        ("Missing issue responses", dq.missing_issue_responses),
        ("Unmapped voters", dq.unmapped_voters),
        ("Ambiguous household mappings", dq.ambiguous_household_mappings),
        ("Consent-excluded records", dq.consent_excluded_records),
    ]
    for metric, val in dq_rows:
        ws_dq.append([safe_excel_cell(metric), int(val)])
    ws_dq.column_dimensions["A"].width = 38
    ws_dq.column_dimensions["B"].width = 18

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
