from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from mapu_api.core.errors import AppError
from mapu_api.modules.assignments.formatting import (
    format_short_booth_address,
    format_short_elector_address,
    format_voter_name,
)
from mapu_api.modules.assignments.models import (
    Assignment,
    BoothDailyAssignment,
    BoothElector,
    HouseholdReference,
)
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.consent.models import ConsentDisposition, ConsentVersion
from mapu_api.modules.organisation.models import (
    AuditEvent,
    Booth,
    Constituency,
    ConstituencyElectorSummary,
    User,
    UserGeographicScope,
    UserRole,
)
from mapu_api.modules.questionnaires.models import Question, SurveyVersion
from mapu_api.modules.questionnaires.workflow import derive_workflow_config, survey_requires_visit_2
from mapu_api.modules.surveys.models import Response, ResponseSelectedOption, Visit
from mapu_api.modules.surveys.schemas import (
    AnswerIn,
    AnswerOut,
    BoothInterviewItemOut,
    BoothOperationAnalyticsOut,
    BoothOperationDetailOut,
    BoothOperationRowOut,
    BoothOperationsRegistryOut,
    CompletionState,
    ConstituencyOperationsOverviewOut,
    InterviewOperationDetailOut,
    InterviewVisitDetailOut,
    OperationsAnswerItemOut,
    OperationsAuditItemOut,
    OperationsBoothAggregateOut,
    OperationsSubmissionDetailOut,
    OperationsSubmissionItemOut,
    OperationsSubmissionListOut,
    OperationsSummaryOut,
    PublishedQuestionnaireRefOut,
    VerifiedElectorSummaryRefOut,
    VisitDetailOut,
)


def _survey_requires_v2_map(db: Session, survey_version_ids: set[UUID]) -> dict[UUID, bool]:
    if not survey_version_ids:
        return {}
    rows = db.execute(
        select(Question.survey_version_id, Question.visit_stage).where(
            Question.survey_version_id.in_(survey_version_ids)
        )
    ).all()
    out: dict[UUID, bool] = {svid: False for svid in survey_version_ids}
    for svid, stg in rows:
        if stg in ("visit_2", "both"):
            out[svid] = True
    return out


def _active_workflow_mode(db: Session) -> str:
    sv = db.scalar(
        select(SurveyVersion)
        .where(SurveyVersion.status == "published")
        .order_by(SurveyVersion.published_at.desc())
        .options(selectinload(SurveyVersion.questions))
    )
    if sv is None:
        return "single_visit"
    return derive_workflow_config(sv.questions).workflow_mode


def _allowed_stages_for_visit(visit_number: int) -> tuple[str, ...]:
    return ("visit_1", "both") if visit_number == 1 else ("visit_2", "both")


def _load_visit_with_responses(db: Session, visit_id: UUID) -> Visit:
    visit = db.scalar(
        select(Visit)
        .where(Visit.id == visit_id)
        .options(selectinload(Visit.responses).selectinload(Response.selected_options))
    )
    if visit is None:
        raise AppError(404, "VISIT_NOT_FOUND", "Visit not found.")
    return visit


def _load_survey_questions_map(db: Session, survey_version_id: UUID) -> dict[UUID, Question]:
    sv = db.scalar(
        select(SurveyVersion)
        .where(SurveyVersion.id == survey_version_id)
        .options(selectinload(SurveyVersion.questions).selectinload(Question.options))
    )
    if sv is None:
        raise AppError(404, "SURVEY_VERSION_NOT_FOUND", "Questionnaire version not found.")
    return {q.id: q for q in sv.questions}


def _to_visit_detail(db: Session, visit: Visit, *, include_answers: bool) -> VisitDetailOut:
    ref = db.get(HouseholdReference, visit.household_reference_id)
    booth = db.get(Booth, ref.booth_id) if ref else None
    assignment = db.get(Assignment, visit.assignment_id)
    elector = (
        db.get(BoothElector, assignment.elector_id)
        if assignment is not None and assignment.elector_id is not None
        else None
    )
    answers: list[AnswerOut] = []
    if include_answers and visit.status == "draft":
        for resp in visit.responses:
            answers.append(
                AnswerOut(
                    question_id=resp.question_id,
                    option_ids=[so.option_id for so in resp.selected_options],
                    yes_no_value=resp.yes_no_value,
                    numeric_value=resp.numeric_value,
                    text_value=resp.text_value,
                )
            )
    q_rows = list(
        db.scalars(select(Question).where(Question.survey_version_id == visit.survey_version_id))
    )
    wf = derive_workflow_config(q_rows)
    return VisitDetailOut(
        id=visit.id,
        household_reference_id=visit.household_reference_id,
        reference_code=ref.reference_code if ref else None,
        booth_id=booth.id if booth else None,
        booth_code=booth.code if booth else None,
        booth_name=booth.display_name if booth else None,
        booth_short=format_short_booth_address(booth.code, booth.display_name) if booth else None,
        elector_id=elector.id if elector else None,
        elector_serial=elector.serial_number if elector else None,
        elector_name=format_voter_name(elector.full_name) if elector else None,
        elector_address=elector.address if elector else None,
        short_address=(
            format_short_elector_address(elector.house_no, elector.section_name, elector.address)
            if elector
            else None
        ),
        assignment_id=visit.assignment_id,
        survey_version_id=visit.survey_version_id,
        consent_version_id=visit.consent_version_id,
        respondent_name=visit.respondent_name,
        respondent_name_consent_at=visit.respondent_name_consent_at,
        visit_number=visit.visit_number,
        status=visit.status,
        version_lock=visit.version_lock,
        consented_at=visit.consented_at,
        started_at=visit.started_at,
        last_saved_at=visit.last_saved_at,
        submitted_at=visit.submitted_at,
        answers=answers,
        workflow_mode=wf.workflow_mode,
        visit_count=wf.visit_count,
        requires_visit_2=wf.requires_visit_2,
    )


def start_or_resume_visit(
    db: Session,
    *,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
    assignment_id: UUID,
    visit_number: int,
    survey_version_id: UUID | None,
    request_id: str,
) -> VisitDetailOut:
    assignment = db.get(Assignment, assignment_id)
    if (
        assignment is None
        or assignment.field_worker_id != field_worker_id
        or assignment.booth_id not in authorized_booths
    ):
        raise AppError(404, "ASSIGNMENT_NOT_FOUND", "Assignment not found.")

    if assignment.status == "declined":
        raise AppError(
            409,
            "CONSENT_DECLINED",
            "Participant declined consent; no survey visit can be created.",
        )
    if assignment.status in ("reassigned", "cancelled"):
        raise AppError(
            409,
            "ASSIGNMENT_INACTIVE",
            f"Assignment is '{assignment.status}' and cannot be used.",
        )

    consent = db.scalar(
        select(ConsentDisposition).where(ConsentDisposition.assignment_id == assignment.id)
    )
    if consent is None:
        raise AppError(
            403,
            "CONSENT_REQUIRED",
            "Voluntary consent must be recorded before starting a survey visit.",
        )
    if consent.outcome != "granted":
        raise AppError(
            409,
            "CONSENT_DECLINED",
            "Participant declined consent; no survey visit can be created.",
        )

    existing = db.scalar(
        select(Visit)
        .where(
            Visit.household_reference_id == assignment.household_reference_id,
            Visit.visit_number == visit_number,
        )
        .options(selectinload(Visit.responses).selectinload(Response.selected_options))
    )
    if existing is not None:
        if existing.field_worker_id != field_worker_id:
            raise AppError(403, "FORBIDDEN", "Visit belongs to another field worker.")
        if existing.status == "submitted":
            raise AppError(
                409,
                "VISIT_ALREADY_SUBMITTED",
                f"Visit {visit_number} has already been submitted.",
            )
        return _to_visit_detail(db, existing, include_answers=True)

    if visit_number == 1:
        if survey_version_id is not None:
            sv = db.get(SurveyVersion, survey_version_id)
            if sv is None or sv.status != "published":
                raise AppError(
                    400,
                    "INVALID_SURVEY_VERSION",
                    "Selected questionnaire version is not published.",
                )
        else:
            sv = db.scalar(
                select(SurveyVersion)
                .where(SurveyVersion.status == "published")
                .order_by(SurveyVersion.published_at.desc())
            )
            if sv is None:
                raise AppError(
                    400,
                    "NO_ACTIVE_QUESTIONNAIRE",
                    "No published questionnaire version is active.",
                )
        pinned_version_id = sv.id
    else:
        visit_1 = db.scalar(
            select(Visit).where(
                Visit.household_reference_id == assignment.household_reference_id,
                Visit.visit_number == 1,
            )
        )
        if visit_1 is None or visit_1.status != "submitted":
            raise AppError(
                409,
                "VISIT_1_NOT_SUBMITTED",
                "Visit 2 can only start after Visit 1 is submitted.",
            )
        v1_questions = list(
            db.scalars(
                select(Question).where(Question.survey_version_id == visit_1.survey_version_id)
            )
        )
        if not survey_requires_visit_2(v1_questions):
            raise AppError(
                409,
                "VISIT_2_NOT_APPLICABLE",
                "This questionnaire version is a single-visit survey and does not use Visit 2.",
            )
        pinned_version_id = visit_1.survey_version_id

    ref = db.get(HouseholdReference, assignment.household_reference_id)
    if ref is None:
        raise AppError(404, "REFERENCE_NOT_FOUND", "Household reference not found.")

    visit = Visit(
        household_reference_id=assignment.household_reference_id,
        assignment_id=assignment.id,
        field_worker_id=field_worker_id,
        survey_version_id=pinned_version_id,
        consent_version_id=consent.consent_version_id,
        visit_number=visit_number,
        status="draft",
        version_lock=1,
        consented_at=consent.recorded_at,
    )
    assignment.status = "in_progress"
    ref.status = "in_progress"
    db.add(visit)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=field_worker_id,
        action=f"visit_{visit_number}.started",
        target_type="visit",
        target_id=visit.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return _to_visit_detail(db, _load_visit_with_responses(db, visit.id), include_answers=True)


def _validate_and_apply_answers(
    db: Session,
    *,
    visit: Visit,
    questions_map: dict[UUID, Question],
    answers: list[AnswerIn],
) -> None:
    allowed_stages = _allowed_stages_for_visit(visit.visit_number)
    seen_q: set[UUID] = set()
    visit.responses.clear()
    db.flush()

    for ans in answers:
        if ans.question_id in seen_q:
            raise AppError(
                422,
                "DUPLICATE_ANSWER",
                f"Duplicate answer for question {ans.question_id}.",
            )
        seen_q.add(ans.question_id)

        q = questions_map.get(ans.question_id)
        if q is None:
            raise AppError(
                422,
                "INVALID_QUESTION",
                "Question does not belong to this visit's questionnaire version.",
            )
        if q.visit_stage not in allowed_stages:
            raise AppError(
                422,
                "WRONG_VISIT_STAGE",
                f"Question '{q.question_key}' belongs to '{q.visit_stage}', not Visit {visit.visit_number}.",
            )

        valid_option_ids = {o.id for o in q.options}
        resp = Response(visit_id=visit.id, question_id=q.id)

        if q.question_type == "single_choice":
            if len(ans.option_ids) > 1:
                raise AppError(
                    422,
                    "INVALID_ANSWER",
                    f"Question '{q.question_key}' allows at most one option.",
                )
            for oid in ans.option_ids:
                if oid not in valid_option_ids:
                    raise AppError(
                        422,
                        "INVALID_OPTION",
                        f"Option {oid} does not belong to question '{q.question_key}'.",
                    )
            for oid in ans.option_ids:
                resp.selected_options.append(ResponseSelectedOption(option_id=oid))

        elif q.question_type == "multiple_choice":
            if len(set(ans.option_ids)) != len(ans.option_ids):
                raise AppError(
                    422,
                    "INVALID_ANSWER",
                    f"Duplicate option IDs for question '{q.question_key}'.",
                )
            rules = q.validation_rules or {}
            max_sel = rules.get("max_selections")
            if isinstance(max_sel, int) and len(ans.option_ids) > max_sel:
                raise AppError(
                    422,
                    "INVALID_ANSWER",
                    f"Question '{q.question_key}' allows at most {max_sel} selections.",
                )
            for oid in ans.option_ids:
                if oid not in valid_option_ids:
                    raise AppError(
                        422,
                        "INVALID_OPTION",
                        f"Option {oid} does not belong to question '{q.question_key}'.",
                    )
                resp.selected_options.append(ResponseSelectedOption(option_id=oid))

        elif q.question_type == "yes_no":
            if ans.yes_no_value is None:
                raise AppError(
                    422,
                    "INVALID_ANSWER",
                    f"Question '{q.question_key}' requires a boolean yes/no value.",
                )
            resp.yes_no_value = ans.yes_no_value

        elif q.question_type == "numeric":
            if ans.numeric_value is None:
                raise AppError(
                    422,
                    "INVALID_ANSWER",
                    f"Question '{q.question_key}' requires a numeric value.",
                )
            rules = q.validation_rules or {}
            if "min" in rules and ans.numeric_value < Decimal(str(rules["min"])):
                raise AppError(
                    422,
                    "INVALID_ANSWER",
                    f"Question '{q.question_key}' must be >= {rules['min']}.",
                )
            if "max" in rules and ans.numeric_value > Decimal(str(rules["max"])):
                raise AppError(
                    422,
                    "INVALID_ANSWER",
                    f"Question '{q.question_key}' must be <= {rules['max']}.",
                )
            resp.numeric_value = ans.numeric_value

        elif q.question_type == "short_structured":
            if ans.text_value is None:
                raise AppError(
                    422,
                    "INVALID_ANSWER",
                    f"Question '{q.question_key}' requires a structured text value.",
                )
            cleaned = "".join(
                ch for ch in ans.text_value.strip() if ch >= " " or ch in ("\n", "\r", "\t")
            )
            max_len = int((q.validation_rules or {}).get("max_length", 2000))
            if len(cleaned) > max_len:
                raise AppError(
                    422,
                    "INVALID_ANSWER",
                    f"Question '{q.question_key}' exceeds max length {max_len}.",
                )
            resp.text_value = cleaned

        visit.responses.append(resp)

    _validate_cross_question_rules(visit=visit, questions_map=questions_map)


def _selected_option_code(q: Question, resp: Response | None) -> str | None:
    if resp is None or not resp.selected_options:
        return None
    opt_id = resp.selected_options[0].option_id
    for opt in q.options:
        if opt.id == opt_id:
            return opt.option_code
    return None


def _validate_cross_question_rules(
    *,
    visit: Visit,
    questions_map: dict[UUID, Question],
) -> None:
    """Enforce cross-question uniqueness rules (e.g., second priority != first priority)."""
    by_key = {q.question_key: q for q in questions_map.values()}
    resp_by_q = {r.question_id: r for r in visit.responses}
    for q in questions_map.values():
        rules = q.validation_rules or {}
        target_key = rules.get("must_differ_from")
        if not target_key:
            continue
        target_q = by_key.get(str(target_key))
        if target_q is None:
            continue
        cur_code = _selected_option_code(q, resp_by_q.get(q.id))
        target_code = _selected_option_code(target_q, resp_by_q.get(target_q.id))
        if cur_code is not None and target_code is not None and cur_code == target_code:
            raise AppError(
                422,
                "DUPLICATE_PRIORITY_CHOICE",
                f"Answer for '{q.question_key}' must differ from '{target_q.question_key}'.",
                {
                    "question_key": q.question_key,
                    "must_differ_from": target_q.question_key,
                    "duplicate_option_code": cur_code,
                },
            )


def save_visit_draft(
    db: Session,
    *,
    visit_id: UUID,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
    version_lock: int,
    answers: list[AnswerIn],
    respondent_name: str | None,
    respondent_name_consent: bool,
    request_id: str,
) -> VisitDetailOut:
    visit = _load_visit_with_responses(db, visit_id)
    assignment = db.get(Assignment, visit.assignment_id)
    if (
        visit.field_worker_id != field_worker_id
        or assignment is None
        or assignment.booth_id not in authorized_booths
    ):
        raise AppError(404, "VISIT_NOT_FOUND", "Visit not found.")
    if visit.status != "draft":
        raise AppError(409, "VISIT_IMMUTABLE", "Submitted visits cannot be modified.")
    if visit.version_lock != version_lock:
        raise AppError(
            409,
            "VERSION_CONFLICT",
            "Draft was modified elsewhere. Reload the latest draft before saving.",
        )

    questions_map = _load_survey_questions_map(db, visit.survey_version_id)
    _validate_and_apply_answers(db, visit=visit, questions_map=questions_map, answers=answers)
    _apply_respondent_name(
        visit, respondent_name=respondent_name, consent_given=respondent_name_consent
    )

    visit.version_lock += 1
    visit.last_saved_at = datetime.now(UTC)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=field_worker_id,
        action=f"visit_{visit.visit_number}.draft_saved",
        target_type="visit",
        target_id=visit.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return _to_visit_detail(db, _load_visit_with_responses(db, visit.id), include_answers=True)


def delete_visit_draft(
    db: Session,
    *,
    visit_id: UUID,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
    request_id: str,
) -> None:
    """Delete an unsubmitted draft visit owned by the field worker. Never deletes submitted visits."""
    visit = _load_visit_with_responses(db, visit_id)
    assignment = db.get(Assignment, visit.assignment_id)
    if (
        visit.field_worker_id != field_worker_id
        or assignment is None
        or assignment.booth_id not in authorized_booths
    ):
        raise AppError(404, "VISIT_NOT_FOUND", "Visit not found.")
    if visit.status != "draft":
        raise AppError(
            409,
            "VISIT_IMMUTABLE",
            "Submitted visits are immutable and cannot be deleted.",
        )

    visit_num = visit.visit_number
    target_id = visit.id
    db.delete(visit)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=field_worker_id,
        action=f"visit_{visit_num}.draft_deleted",
        target_type="visit",
        target_id=target_id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()


def _has_complete_answer(q: Question, resp: Response | None) -> bool:
    if resp is None:
        return False
    if q.question_type == "single_choice":
        return len(resp.selected_options) == 1
    if q.question_type == "multiple_choice":
        min_sel = int((q.validation_rules or {}).get("min_selections", 1))
        return len(resp.selected_options) >= max(1, min_sel)
    if q.question_type == "yes_no":
        return resp.yes_no_value is not None
    if q.question_type == "numeric":
        return resp.numeric_value is not None
    if q.question_type == "short_structured":
        return bool(resp.text_value and resp.text_value.strip())
    return False


def _apply_respondent_name(
    visit: Visit, *, respondent_name: str | None, consent_given: bool
) -> None:
    """Keep respondent identity optional and only persist it after its separate opt-in."""
    cleaned = respondent_name.strip() if respondent_name else ""
    if cleaned and not consent_given:
        raise AppError(
            422,
            "RESPONDENT_NAME_CONSENT_REQUIRED",
            "Explicit consent is required before saving a respondent name.",
        )
    visit.respondent_name = (cleaned or None) if consent_given else None
    if consent_given and visit.respondent_name_consent_at is None:
        visit.respondent_name_consent_at = datetime.now(UTC)
    elif not consent_given:
        visit.respondent_name_consent_at = None


def submit_visit(
    db: Session,
    *,
    visit_id: UUID,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
    version_lock: int | None,
    answers: list[AnswerIn] | None,
    respondent_name: str | None,
    respondent_name_consent: bool,
    idempotency_key: str | None,
    request_id: str,
) -> Visit:
    visit = _load_visit_with_responses(db, visit_id)
    assignment = db.get(Assignment, visit.assignment_id)
    if (
        visit.field_worker_id != field_worker_id
        or assignment is None
        or assignment.booth_id not in authorized_booths
    ):
        raise AppError(404, "VISIT_NOT_FOUND", "Visit not found.")

    if visit.status == "submitted":
        if idempotency_key and visit.idempotency_key == idempotency_key:
            return visit
        raise AppError(409, "DUPLICATE_SUBMISSION", "Visit has already been submitted.")

    if version_lock is not None and visit.version_lock != version_lock:
        raise AppError(
            409,
            "VERSION_CONFLICT",
            "Draft version is stale. Reload before submitting.",
        )

    questions_map = _load_survey_questions_map(db, visit.survey_version_id)
    _apply_respondent_name(
        visit, respondent_name=respondent_name, consent_given=respondent_name_consent
    )
    if answers is not None:
        _validate_and_apply_answers(db, visit=visit, questions_map=questions_map, answers=answers)
        db.flush()

    allowed_stages = _allowed_stages_for_visit(visit.visit_number)
    resp_by_q = {r.question_id: r for r in visit.responses}
    missing = [
        q.question_key
        for q in questions_map.values()
        if q.visit_stage in allowed_stages
        and q.is_required
        and not _has_complete_answer(q, resp_by_q.get(q.id))
    ]
    if missing:
        raise AppError(
            422,
            "MISSING_REQUIRED_ANSWERS",
            f"Missing required answers for: {', '.join(sorted(missing))}",
            {"missing_question_keys": sorted(missing)},
        )

    _validate_cross_question_rules(visit=visit, questions_map=questions_map)

    now = datetime.now(UTC)
    visit.status = "submitted"
    visit.submitted_at = now
    visit.last_saved_at = now
    visit.version_lock += 1
    visit.idempotency_key = idempotency_key

    requires_v2 = survey_requires_visit_2(questions_map.values())
    completes_workflow = visit.visit_number == 2 or (visit.visit_number == 1 and not requires_v2)

    ref = db.get(HouseholdReference, visit.household_reference_id)
    if completes_workflow:
        assignment.status = "completed"
        assignment.valid_to = now
        if ref:
            ref.status = "completed"
    else:
        assignment.status = "in_progress"
        if ref:
            ref.status = "in_progress"

    db.flush()
    record_audit_event(
        db,
        actor_user_id=field_worker_id,
        action=f"visit_{visit.visit_number}.submitted",
        target_type="visit",
        target_id=visit.id,
        outcome="success",
        request_id=request_id,
    )
    if completes_workflow:
        record_audit_event(
            db,
            actor_user_id=field_worker_id,
            action="submission.completed",
            target_type="assignment",
            target_id=assignment.id,
            outcome="success",
            request_id=request_id,
        )
        daily_rows = list(
            db.scalars(
                select(BoothDailyAssignment).where(
                    BoothDailyAssignment.booth_id == assignment.booth_id,
                    BoothDailyAssignment.field_worker_id == field_worker_id,
                    BoothDailyAssignment.status.in_(("assigned", "accepted", "in_progress")),
                )
            )
        )
        for d_row in daily_rows:
            d_row.status = "completed"
            d_row.updated_by = field_worker_id
    db.commit()
    db.refresh(visit)
    return visit


def list_submissions_metadata(
    db: Session,
    *,
    field_worker_id: UUID | None,
    allowed_booths: set[UUID] | None,
    limit: int,
    offset: int,
) -> list[dict]:
    stmt = (
        select(
            Visit,
            HouseholdReference.reference_code,
            Booth.id,
            Booth.code,
            SurveyVersion.title,
            SurveyVersion.version_number,
        )
        .join(HouseholdReference, HouseholdReference.id == Visit.household_reference_id)
        .join(Booth, Booth.id == HouseholdReference.booth_id)
        .join(SurveyVersion, SurveyVersion.id == Visit.survey_version_id)
        .order_by(Visit.last_saved_at.desc())
    )
    if field_worker_id is not None:
        stmt = stmt.where(Visit.field_worker_id == field_worker_id)
    if allowed_booths is not None:
        if not allowed_booths:
            return []
        stmt = stmt.where(Booth.id.in_(allowed_booths))

    rows = db.execute(stmt.offset(offset).limit(limit)).all()
    sv_ids = {visit.survey_version_id for visit, *_ in rows}
    req_v2_map = _survey_requires_v2_map(db, sv_ids)
    asg_ids = [visit.assignment_id for visit, *_ in rows]
    elector_by_asg: dict[UUID, BoothElector | None] = {}
    if asg_ids:
        asg_rows = list(db.scalars(select(Assignment).where(Assignment.id.in_(asg_ids))))
        el_ids = {a.elector_id for a in asg_rows if a.elector_id is not None}
        el_map = (
            {e.id: e for e in db.scalars(select(BoothElector).where(BoothElector.id.in_(el_ids)))}
            if el_ids
            else {}
        )
        for a in asg_rows:
            elector_by_asg[a.id] = el_map.get(a.elector_id) if a.elector_id else None

    items = []
    for visit, ref_code, booth_id, booth_code, sv_title, sv_num in rows:
        req_v2 = req_v2_map.get(visit.survey_version_id, True)
        if visit.status == "draft":
            next_action = f"resume_visit_{visit.visit_number}"
        elif visit.visit_number == 1 and req_v2:
            next_action = "start_visit_2"
        else:
            next_action = "completed"
        el = elector_by_asg.get(visit.assignment_id)
        items.append(
            {
                "visit_id": visit.id,
                "household_reference_id": visit.household_reference_id,
                "reference_code": ref_code,
                "booth_id": booth_id,
                "booth_code": booth_code,
                "assignment_id": visit.assignment_id,
                "field_worker_id": visit.field_worker_id,
                "survey_version_id": visit.survey_version_id,
                "survey_title": sv_title,
                "survey_version_number": sv_num,
                "visit_number": visit.visit_number,
                "status": visit.status,
                "started_at": visit.started_at,
                "last_saved_at": visit.last_saved_at,
                "submitted_at": visit.submitted_at,
                "next_action": next_action,
                "workflow_mode": "two_visit" if req_v2 else "single_visit",
                "requires_visit_2": req_v2,
                "elector_name": format_voter_name(el.full_name) if el else None,
                "short_address": (
                    format_short_elector_address(el.house_no, el.section_name, el.address)
                    if el
                    else None
                ),
            }
        )
    return items


def _pct(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round((numerator / denominator) * 100.0, 2)


def _derive_review_status(
    visit_status: str,
    visit_number: int,
    assignment_status: str,
    *,
    requires_visit_2: bool = True,
) -> str:
    if visit_status == "draft":
        return "draft_in_progress"
    if visit_number == 2 or assignment_status == "completed" or not requires_visit_2:
        return "verified_complete"
    return "visit_1_submitted_awaiting_visit_2"


def _apply_date_bounds(
    date_from: date | None, date_to: date | None
) -> tuple[datetime | None, datetime | None]:
    start_dt = datetime.combine(date_from, time.min, tzinfo=UTC) if date_from is not None else None
    end_dt = datetime.combine(date_to, time.max, tzinfo=UTC) if date_to is not None else None
    return start_dt, end_dt


def _resolve_scoped_booth_ids(
    db: Session,
    *,
    allowed_booths: set[UUID] | None,
    constituency_id: UUID | None,
    booth_id: UUID | None = None,
) -> set[UUID] | None:
    """Return effective booth IDs after combining RBAC scope and optional constituency/booth filters."""
    effective = allowed_booths
    if constituency_id is not None:
        c_booths = set(db.scalars(select(Booth.id).where(Booth.constituency_id == constituency_id)))
        effective = c_booths if effective is None else (effective & c_booths)
    if booth_id is not None:
        b_set = {booth_id}
        effective = b_set if effective is None else (effective & b_set)
    return effective


def get_operations_summary(
    db: Session,
    *,
    allowed_booths: set[UUID] | None,
    constituency_id: UUID | None = None,
    booth_id: UUID | None = None,
    questionnaire_code: str | None = None,
    survey_version_id: UUID | None = None,
    visit_stage: int | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> OperationsSummaryOut:
    now = datetime.now(UTC)
    start_dt, end_dt = _apply_date_bounds(date_from, date_to)
    effective_booths = _resolve_scoped_booth_ids(
        db, allowed_booths=allowed_booths, constituency_id=constituency_id, booth_id=booth_id
    )

    pub_stmt = (
        select(SurveyVersion)
        .where(SurveyVersion.status == "published")
        .order_by(SurveyVersion.published_at.desc(), SurveyVersion.code)
    )
    if questionnaire_code:
        pub_stmt = pub_stmt.where(SurveyVersion.code == questionnaire_code)
    if survey_version_id is not None:
        pub_stmt = pub_stmt.where(SurveyVersion.id == survey_version_id)
    published_versions = list(db.scalars(pub_stmt))

    published_refs = [
        PublishedQuestionnaireRefOut(
            id=sv.id,
            code=sv.code,
            version_number=sv.version_number,
            title=sv.title,
            status=sv.status,
            published_at=sv.published_at,
        )
        for sv in published_versions
    ]

    if effective_booths is not None and not effective_booths:
        warnings = []
        if not published_refs:
            warnings.append("No published questionnaire version is active.")
        warnings.append("No authorised operational records exist in the selected geographic scope.")
        return OperationsSummaryOut(
            generated_at=now,
            published_questionnaires_count=len(published_refs),
            published_questionnaires=published_refs,
            total_assigned_visits=0,
            pending_assignments=0,
            in_progress_assignments=0,
            completed_assignments=0,
            declined_assignments=0,
            submitted_visits=0,
            draft_visits=0,
            pending_visits=0,
            visit_1_submitted=0,
            visit_1_draft=0,
            visit_1_completion_pct=None,
            visit_2_submitted=0,
            visit_2_draft=0,
            visit_2_completion_pct=None,
            submitted_responses=0,
            draft_responses=0,
            consent_granted=0,
            consent_declined=0,
            consent_total=0,
            consent_acceptance_pct=None,
            failed_or_rejected_events_30d=0,
            synthetic_submissions_count=0,
            data_freshness_at=None,
            data_quality_warnings=warnings,
        )

    # Active/historical assignments (excluding reassigned/cancelled duplicates)
    asg_stmt = select(Assignment).where(Assignment.status.notin_(("reassigned", "cancelled")))
    if effective_booths is not None:
        asg_stmt = asg_stmt.where(Assignment.booth_id.in_(effective_booths))
    if start_dt is not None:
        asg_stmt = asg_stmt.where(Assignment.created_at >= start_dt)
    if end_dt is not None:
        asg_stmt = asg_stmt.where(Assignment.created_at <= end_dt)
    assignments = list(db.scalars(asg_stmt))

    total_assigned = len(assignments)
    pending_asg = sum(1 for a in assignments if a.status in ("assigned", "pending"))
    in_progress_asg = sum(1 for a in assignments if a.status == "in_progress")
    completed_asg = sum(1 for a in assignments if a.status == "completed")
    declined_asg = sum(1 for a in assignments if a.status == "declined")

    # Consent aggregates within scope
    consent_stmt = select(ConsentDisposition).join(
        Assignment, Assignment.id == ConsentDisposition.assignment_id
    )
    if effective_booths is not None:
        consent_stmt = consent_stmt.where(Assignment.booth_id.in_(effective_booths))
    if start_dt is not None:
        consent_stmt = consent_stmt.where(ConsentDisposition.recorded_at >= start_dt)
    if end_dt is not None:
        consent_stmt = consent_stmt.where(ConsentDisposition.recorded_at <= end_dt)
    consents = list(db.scalars(consent_stmt))
    consent_granted = sum(1 for c in consents if c.outcome == "granted")
    consent_declined = sum(1 for c in consents if c.outcome == "declined")
    consent_total = consent_granted + consent_declined

    # Scoped visits + synthetic flag
    visit_stmt = (
        select(Visit, HouseholdReference.is_synthetic)
        .join(HouseholdReference, HouseholdReference.id == Visit.household_reference_id)
        .join(SurveyVersion, SurveyVersion.id == Visit.survey_version_id)
    )
    if effective_booths is not None:
        visit_stmt = visit_stmt.where(HouseholdReference.booth_id.in_(effective_booths))
    if questionnaire_code:
        visit_stmt = visit_stmt.where(SurveyVersion.code == questionnaire_code)
    if survey_version_id is not None:
        visit_stmt = visit_stmt.where(Visit.survey_version_id == survey_version_id)
    if visit_stage in (1, 2):
        visit_stmt = visit_stmt.where(Visit.visit_number == visit_stage)
    if status in ("draft", "submitted"):
        visit_stmt = visit_stmt.where(Visit.status == status)
    if start_dt is not None:
        visit_stmt = visit_stmt.where(Visit.last_saved_at >= start_dt)
    if end_dt is not None:
        visit_stmt = visit_stmt.where(Visit.last_saved_at <= end_dt)

    visit_rows = list(db.execute(visit_stmt).all())
    visits = [v for v, _ in visit_rows]
    visit_ids = [v.id for v in visits]

    submitted_visits = sum(1 for v in visits if v.status == "submitted")
    draft_visits = sum(1 for v in visits if v.status == "draft")
    visit_1_submitted = sum(1 for v in visits if v.visit_number == 1 and v.status == "submitted")
    visit_1_draft = sum(1 for v in visits if v.visit_number == 1 and v.status == "draft")
    visit_2_submitted = sum(1 for v in visits if v.visit_number == 2 and v.status == "submitted")
    visit_2_draft = sum(1 for v in visits if v.visit_number == 2 and v.status == "draft")
    synthetic_submissions = sum(1 for v, is_syn in visit_rows if is_syn and v.status == "submitted")

    submitted_responses = 0
    draft_responses = 0
    if visit_ids:
        resp_counts = db.execute(
            select(Visit.status, func.count(Response.id))
            .join(Response, Response.visit_id == Visit.id)
            .where(Visit.id.in_(visit_ids))
            .group_by(Visit.status)
        ).all()
        for v_status, cnt in resp_counts:
            if v_status == "submitted":
                submitted_responses = int(cnt)
            elif v_status == "draft":
                draft_responses = int(cnt)

    cutoff_30d = now - timedelta(days=30)
    failed_stmt = select(func.count(AuditEvent.id)).where(
        AuditEvent.occurred_at >= cutoff_30d,
        AuditEvent.outcome != "success",
        AuditEvent.target_type.in_(("visit", "consent_disposition", "assignment")),
    )
    if effective_booths is not None:
        scoped_target_ids = list(visit_ids) + [a.id for a in assignments] + [c.id for c in consents]
        if scoped_target_ids:
            failed_stmt = failed_stmt.where(AuditEvent.target_id.in_(scoped_target_ids))
        else:
            failed_stmt = None
    failed_events = int(db.scalar(failed_stmt) or 0) if failed_stmt is not None else 0

    timestamps: list[datetime] = [v.last_saved_at for v in visits]
    timestamps.extend(c.recorded_at for c in consents)
    timestamps.extend(a.updated_at for a in assignments)
    freshness_at = max(timestamps) if timestamps else None

    warnings: list[str] = []
    if not published_refs:
        warnings.append("No published questionnaire version is currently active.")
    if total_assigned == 0:
        warnings.append("No survey assignments have been recorded in the selected scope.")
    stale_drafts = sum(
        1 for v in visits if v.status == "draft" and (now - v.last_saved_at) > timedelta(hours=24)
    )
    if stale_drafts > 0:
        warnings.append(
            f"{stale_drafts} draft visit(s) have been unsubmitted for more than 24 hours."
        )
    if synthetic_submissions > 0:
        warnings.append(
            f"{synthetic_submissions} submitted visit(s) are explicitly marked synthetic test records."
        )

    pending_visits = max(0, total_assigned - completed_asg - declined_asg)

    # Per-booth non-identifying operational aggregates (only booths with activity)
    active_booth_ids: set[UUID] = {a.booth_id for a in assignments}
    asg_booth_map = {a.id: a.booth_id for a in assignments}
    resp_per_visit: dict[UUID, int] = {}
    if visit_ids:
        for vid, cnt in db.execute(
            select(Response.visit_id, func.count(Response.id))
            .where(Response.visit_id.in_(visit_ids))
            .group_by(Response.visit_id)
        ).all():
            resp_per_visit[vid] = int(cnt)

    booth_aggregates: list[OperationsBoothAggregateOut] = []
    if active_booth_ids:
        booth_meta_rows = db.execute(
            select(Booth, Constituency.code)
            .join(Constituency, Constituency.id == Booth.constituency_id)
            .where(Booth.id.in_(active_booth_ids))
            .order_by(Constituency.code, Booth.code)
        ).all()
        for booth_obj, c_code in booth_meta_rows:
            bid = booth_obj.id
            b_asgs = [a for a in assignments if a.booth_id == bid]
            b_asg_ids = {a.id for a in b_asgs}
            b_visits = [v for v in visits if v.assignment_id in b_asg_ids]
            b_consents = [c for c in consents if asg_booth_map.get(c.assignment_id) == bid]
            b_ts = [a.updated_at for a in b_asgs] + [v.last_saved_at for v in b_visits]
            booth_aggregates.append(
                OperationsBoothAggregateOut(
                    booth_id=bid,
                    booth_code=booth_obj.code,
                    booth_name=booth_obj.display_name,
                    constituency_code=c_code,
                    total_assigned=len(b_asgs),
                    submitted_visits=sum(1 for v in b_visits if v.status == "submitted"),
                    draft_visits=sum(1 for v in b_visits if v.status == "draft"),
                    visit_1_submitted=sum(
                        1 for v in b_visits if v.visit_number == 1 and v.status == "submitted"
                    ),
                    visit_2_submitted=sum(
                        1 for v in b_visits if v.visit_number == 2 and v.status == "submitted"
                    ),
                    consent_granted=sum(1 for c in b_consents if c.outcome == "granted"),
                    consent_declined=sum(1 for c in b_consents if c.outcome == "declined"),
                    submitted_responses=sum(
                        resp_per_visit.get(v.id, 0) for v in b_visits if v.status == "submitted"
                    ),
                    last_activity_at=max(b_ts) if b_ts else None,
                )
            )

    return OperationsSummaryOut(
        generated_at=now,
        published_questionnaires_count=len(published_refs),
        published_questionnaires=published_refs,
        total_assigned_visits=total_assigned,
        pending_assignments=pending_asg,
        in_progress_assignments=in_progress_asg,
        completed_assignments=completed_asg,
        declined_assignments=declined_asg,
        submitted_visits=submitted_visits,
        draft_visits=draft_visits,
        pending_visits=pending_visits,
        visit_1_submitted=visit_1_submitted,
        visit_1_draft=visit_1_draft,
        visit_1_completion_pct=_pct(visit_1_submitted, total_assigned),
        visit_2_submitted=visit_2_submitted,
        visit_2_draft=visit_2_draft,
        visit_2_completion_pct=_pct(visit_2_submitted, total_assigned),
        submitted_responses=submitted_responses,
        draft_responses=draft_responses,
        consent_granted=consent_granted,
        consent_declined=consent_declined,
        consent_total=consent_total,
        consent_acceptance_pct=_pct(consent_granted, consent_total),
        failed_or_rejected_events_30d=failed_events,
        synthetic_submissions_count=synthetic_submissions,
        data_freshness_at=freshness_at,
        data_quality_warnings=warnings,
        booth_aggregates=booth_aggregates,
        active_workflow_mode=_active_workflow_mode(db),  # type: ignore[arg-type]
    )


def list_operations_submissions(
    db: Session,
    *,
    allowed_booths: set[UUID] | None,
    constituency_id: UUID | None = None,
    booth_id: UUID | None = None,
    questionnaire_code: str | None = None,
    survey_version_id: UUID | None = None,
    visit_stage: int | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = None,
    limit: int = 25,
    offset: int = 0,
) -> OperationsSubmissionListOut:
    start_dt, end_dt = _apply_date_bounds(date_from, date_to)
    effective_booths = _resolve_scoped_booth_ids(
        db, allowed_booths=allowed_booths, constituency_id=constituency_id, booth_id=booth_id
    )
    if effective_booths is not None and not effective_booths:
        return OperationsSubmissionListOut(items=[], total=0, limit=limit, offset=offset)

    resp_count_sq = (
        select(Response.visit_id, func.count(Response.id).label("resp_count"))
        .group_by(Response.visit_id)
        .subquery()
    )

    base_stmt = (
        select(
            Visit,
            HouseholdReference.reference_code,
            HouseholdReference.is_synthetic,
            Constituency.id.label("constituency_id"),
            Constituency.code.label("constituency_code"),
            Constituency.name.label("constituency_name"),
            Booth.id.label("booth_id"),
            Booth.code.label("booth_code"),
            Booth.display_name.label("booth_name"),
            Assignment.status.label("assignment_status"),
            SurveyVersion.code.label("survey_code"),
            SurveyVersion.title.label("survey_title"),
            SurveyVersion.version_number.label("survey_version_number"),
            ConsentVersion.version.label("consent_version"),
            func.coalesce(resp_count_sq.c.resp_count, 0).label("response_count"),
            BoothElector.full_name.label("elector_name"),
            BoothElector.house_no.label("elector_house_no"),
            BoothElector.section_name.label("elector_section"),
            BoothElector.address.label("elector_address"),
        )
        .join(HouseholdReference, HouseholdReference.id == Visit.household_reference_id)
        .join(Booth, Booth.id == HouseholdReference.booth_id)
        .join(Constituency, Constituency.id == Booth.constituency_id)
        .join(Assignment, Assignment.id == Visit.assignment_id)
        .outerjoin(BoothElector, BoothElector.id == Assignment.elector_id)
        .join(SurveyVersion, SurveyVersion.id == Visit.survey_version_id)
        .join(ConsentVersion, ConsentVersion.id == Visit.consent_version_id)
        .outerjoin(resp_count_sq, resp_count_sq.c.visit_id == Visit.id)
    )

    if effective_booths is not None:
        base_stmt = base_stmt.where(Booth.id.in_(effective_booths))
    if questionnaire_code:
        base_stmt = base_stmt.where(SurveyVersion.code == questionnaire_code)
    if survey_version_id is not None:
        base_stmt = base_stmt.where(Visit.survey_version_id == survey_version_id)
    if visit_stage in (1, 2):
        base_stmt = base_stmt.where(Visit.visit_number == visit_stage)
    if status in ("draft", "submitted"):
        base_stmt = base_stmt.where(Visit.status == status)
    if start_dt is not None:
        base_stmt = base_stmt.where(Visit.last_saved_at >= start_dt)
    if end_dt is not None:
        base_stmt = base_stmt.where(Visit.last_saved_at <= end_dt)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        base_stmt = base_stmt.where(
            or_(
                HouseholdReference.reference_code.ilike(pattern),
                Booth.code.ilike(pattern),
                Booth.display_name.ilike(pattern),
                BoothElector.full_name.ilike(pattern),
                BoothElector.address.ilike(pattern),
                SurveyVersion.code.ilike(pattern),
                SurveyVersion.title.ilike(pattern),
            )
        )

    total = int(db.scalar(select(func.count()).select_from(base_stmt.subquery())) or 0)
    rows = db.execute(
        base_stmt.order_by(Visit.submitted_at.desc().nullslast(), Visit.last_saved_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    sub_sv_ids = {row[0].survey_version_id for row in rows}
    sub_req_v2 = _survey_requires_v2_map(db, sub_sv_ids)

    items: list[OperationsSubmissionItemOut] = []
    for row in rows:
        visit: Visit = row[0]
        items.append(
            OperationsSubmissionItemOut(
                visit_id=visit.id,
                household_reference_id=visit.household_reference_id,
                reference_code=row.reference_code,
                is_synthetic=bool(row.is_synthetic),
                constituency_id=row.constituency_id,
                constituency_code=row.constituency_code,
                constituency_name=row.constituency_name,
                booth_id=row.booth_id,
                booth_code=row.booth_code,
                booth_name=row.booth_name,
                booth_short=format_short_booth_address(row.booth_code, row.booth_name),
                elector_name=format_voter_name(row.elector_name),
                short_address=(
                    format_short_elector_address(
                        row.elector_house_no, row.elector_section, row.elector_address
                    )
                    if row.elector_name
                    else None
                ),
                assignment_id=visit.assignment_id,
                assignment_status=row.assignment_status,
                survey_version_id=visit.survey_version_id,
                survey_code=row.survey_code,
                survey_title=row.survey_title,
                survey_version_number=row.survey_version_number,
                visit_number=visit.visit_number,
                status=visit.status,
                review_status=_derive_review_status(
                    visit.status,
                    visit.visit_number,
                    row.assignment_status,
                    requires_visit_2=sub_req_v2.get(visit.survey_version_id, True),
                ),
                consent_outcome="granted",
                consent_version=row.consent_version,
                consented_at=visit.consented_at,
                response_count=int(row.response_count),
                started_at=visit.started_at,
                last_saved_at=visit.last_saved_at,
                submitted_at=visit.submitted_at,
            )
        )

    return OperationsSubmissionListOut(items=items, total=total, limit=limit, offset=offset)


def get_operations_submission_detail(
    db: Session,
    *,
    visit_id: UUID,
    allowed_booths: set[UUID] | None,
) -> OperationsSubmissionDetailOut:
    visit = _load_visit_with_responses(db, visit_id)
    ref = db.get(HouseholdReference, visit.household_reference_id)
    assignment = db.get(Assignment, visit.assignment_id)
    if ref is None or assignment is None:
        raise AppError(404, "SUBMISSION_NOT_FOUND", "Submission not found.")
    if allowed_booths is not None and ref.booth_id not in allowed_booths:
        raise AppError(404, "SUBMISSION_NOT_FOUND", "Submission not found.")

    booth = db.get(Booth, ref.booth_id)
    constituency = db.get(Constituency, booth.constituency_id) if booth else None
    consent_version = db.get(ConsentVersion, visit.consent_version_id)
    consent_disp = db.scalar(
        select(ConsentDisposition).where(ConsentDisposition.assignment_id == assignment.id)
    )
    sv = db.scalar(
        select(SurveyVersion)
        .where(SurveyVersion.id == visit.survey_version_id)
        .options(selectinload(SurveyVersion.questions).selectinload(Question.options))
    )
    if booth is None or constituency is None or consent_version is None or sv is None:
        raise AppError(404, "SUBMISSION_NOT_FOUND", "Submission metadata is incomplete.")

    allowed_stages = _allowed_stages_for_visit(visit.visit_number)
    stage_questions = sorted(
        [q for q in sv.questions if q.visit_stage in allowed_stages],
        key=lambda q: q.display_order,
    )
    resp_by_q = {r.question_id: r for r in visit.responses}

    answer_items: list[OperationsAnswerItemOut] = []
    required_count = 0
    required_answered = 0
    answered_count = 0

    for q in stage_questions:
        if q.is_required:
            required_count += 1
        resp = resp_by_q.get(q.id)
        complete = _has_complete_answer(q, resp)
        if complete:
            answered_count += 1
            if q.is_required:
                required_answered += 1
        opt_map = {o.id: o.option_label for o in q.options}
        selected_labels = (
            [opt_map[so.option_id] for so in resp.selected_options if so.option_id in opt_map]
            if resp
            else []
        )
        answer_items.append(
            OperationsAnswerItemOut(
                question_id=q.id,
                question_key=q.question_key,
                prompt_text=q.prompt_text,
                question_type=q.question_type,
                visit_stage=q.visit_stage,
                display_order=q.display_order,
                is_required=q.is_required,
                selected_option_labels=selected_labels,
                yes_no_value=resp.yes_no_value if resp else None,
                numeric_value=resp.numeric_value if resp else None,
                text_value=resp.text_value if resp else None,
            )
        )

    validation_status = (
        "valid_complete"
        if visit.status == "submitted" and required_answered >= required_count
        else "incomplete_draft"
    )

    target_ids = [visit.id, assignment.id]
    if consent_disp is not None:
        target_ids.append(consent_disp.id)

    audit_rows = list(
        db.scalars(
            select(AuditEvent)
            .where(AuditEvent.target_id.in_(target_ids))
            .order_by(AuditEvent.occurred_at.asc())
        )
    )

    elector_obj = (
        db.get(BoothElector, assignment.elector_id) if assignment.elector_id is not None else None
    )
    return OperationsSubmissionDetailOut(
        visit_id=visit.id,
        household_reference_id=visit.household_reference_id,
        reference_code=ref.reference_code,
        is_synthetic=ref.is_synthetic,
        constituency_id=constituency.id,
        constituency_code=constituency.code,
        constituency_name=constituency.name,
        booth_id=booth.id,
        booth_code=booth.code,
        booth_name=booth.display_name,
        booth_short=format_short_booth_address(booth.code, booth.display_name),
        elector_name=format_voter_name(elector_obj.full_name) if elector_obj else None,
        respondent_name=visit.respondent_name if allowed_booths is None else None,
        short_address=(
            format_short_elector_address(
                elector_obj.house_no, elector_obj.section_name, elector_obj.address
            )
            if elector_obj
            else None
        ),
        assignment_id=assignment.id,
        assignment_status=assignment.status,
        survey_version_id=sv.id,
        survey_code=sv.code,
        survey_title=sv.title,
        survey_version_number=sv.version_number,
        visit_number=visit.visit_number,
        status=visit.status,
        review_status=_derive_review_status(visit.status, visit.visit_number, assignment.status),
        version_lock=visit.version_lock,
        idempotency_key_present=bool(visit.idempotency_key),
        consent_outcome=consent_disp.outcome if consent_disp else "granted",
        consent_version=consent_version.version,
        consented_at=visit.consented_at,
        started_at=visit.started_at,
        last_saved_at=visit.last_saved_at,
        submitted_at=visit.submitted_at,
        validation_status=validation_status,
        answered_count=answered_count,
        required_count=required_count,
        answers=answer_items,
        audit_history=[
            OperationsAuditItemOut(
                id=ev.id,
                action=ev.action,
                target_type=ev.target_type,
                target_id=ev.target_id,
                outcome=ev.outcome,
                request_id=ev.request_id,
                created_at=ev.occurred_at,
            )
            for ev in audit_rows
        ],
    )


def _derive_state_name(constituency_code: str, source_reference: str | None) -> str:
    src = (source_reference or "").lower()
    if constituency_code.upper().startswith("AC-") or "goa" in src:
        return "Goa"
    if constituency_code.upper().startswith("SYN-") or "synthetic" in src:
        return "Synthetic / Local"
    return "Unspecified"


def _derive_metadata_verification(source_reference: str | None) -> str:
    if not source_reference:
        return "UNVERIFIED"
    lower = source_reference.lower()
    if "synthetic" in lower:
        return "SYNTHETIC"
    if (
        "ceo.goa.gov.in" in lower
        or "ceogoa.nic.in" in lower
        or "eci.gov.in" in lower
        or "sha256:" in lower
    ):
        return "VERIFIED"
    return "UNVERIFIED"


def _classify_interview_state(
    assignment_status: str,
    consent_outcome: str | None,
    v1: Visit | None,
    v2: Visit | None,
    *,
    has_validation_failure: bool = False,
    v1_requires_visit_2: bool = True,
) -> CompletionState:
    if has_validation_failure:
        return "VALIDATION_FAILED"
    if consent_outcome == "declined" or assignment_status == "declined":
        return "CONSENT_DECLINED"
    if v2 is not None and v2.status == "submitted":
        return "COMPLETED"
    if assignment_status == "completed":
        return "COMPLETED"
    if v2 is not None and v2.status == "draft":
        return "DRAFT"
    if v1 is not None and v1.status == "submitted":
        return "VISIT_2_PENDING" if v1_requires_visit_2 else "COMPLETED"
    if v1 is not None and v1.status == "draft":
        return "DRAFT"
    if consent_outcome == "granted":
        return "CONSENT_GRANTED"
    if assignment_status == "in_progress":
        return "IN_PROGRESS"
    return "NOT_STARTED"


def _classify_booth_state(
    interview_states: list[CompletionState],
    *,
    has_assigned_surveyor: bool = False,
) -> CompletionState:
    if not interview_states:
        return "NOT_STARTED"
    if any(s == "VALIDATION_FAILED" for s in interview_states):
        return "VALIDATION_FAILED"
    if all(s == "COMPLETED" for s in interview_states):
        return "COMPLETED"
    if all(s == "CONSENT_DECLINED" for s in interview_states):
        return "CONSENT_DECLINED"
    if any(s == "DRAFT" for s in interview_states):
        return "DRAFT"
    if any(s == "VISIT_2_PENDING" for s in interview_states):
        return "VISIT_2_PENDING"
    if any(s == "VISIT_1_SUBMITTED" for s in interview_states):
        return "VISIT_1_SUBMITTED"
    if any(s == "COMPLETED" for s in interview_states):
        return "IN_PROGRESS"
    if any(s == "CONSENT_GRANTED" for s in interview_states):
        return "CONSENT_GRANTED"
    if any(s == "IN_PROGRESS" for s in interview_states):
        return "IN_PROGRESS"
    return "IN_PROGRESS" if has_assigned_surveyor else "NOT_STARTED"


def _build_booth_surveyor_map(
    db: Session,
    *,
    booth_ids: set[UUID],
    assignments: list[Assignment],
    include_names: bool,
) -> dict[UUID, list[str]]:
    if not booth_ids:
        return {}
    names_by_booth: dict[UUID, set[str]] = {bid: set() for bid in booth_ids}

    scope_rows = db.execute(
        select(UserGeographicScope.booth_id, User.display_name)
        .join(User, User.id == UserGeographicScope.user_id)
        .join(UserRole, UserRole.user_id == User.id)
        .where(
            UserGeographicScope.booth_id.in_(booth_ids),
            UserGeographicScope.expires_at.is_(None),
            UserRole.role_code == "FIELD_WORKER",
            UserRole.revoked_at.is_(None),
            User.status == "active",
        )
    ).all()
    for bid, display_name in scope_rows:
        if bid is not None and bid in names_by_booth:
            names_by_booth[bid].add(display_name)

    fw_ids = {a.field_worker_id for a in assignments if a.booth_id in names_by_booth}
    if fw_ids:
        fw_names = dict(
            db.execute(select(User.id, User.display_name).where(User.id.in_(fw_ids))).all()
        )
        for a in assignments:
            if a.booth_id in names_by_booth and a.field_worker_id in fw_names:
                names_by_booth[a.booth_id].add(fw_names[a.field_worker_id])

    if not include_names:
        return {
            bid: [f"Surveyor #{i + 1}" for i in range(len(s))] for bid, s in names_by_booth.items()
        }
    return {bid: sorted(s) for bid, s in names_by_booth.items()}


def list_booth_operations(
    db: Session,
    *,
    allowed_booths: set[UUID] | None,
    include_surveyor_names: bool,
    constituency_id: UUID | None = None,
    state_name: str | None = None,
    search: str | None = None,
    completion_state: str | None = None,
    assigned_filter: str | None = None,
    sort_by: str = "booth_code",
    sort_dir: str = "asc",
    limit: int = 50,
    offset: int = 0,
) -> BoothOperationsRegistryOut:
    now = datetime.now(UTC)
    effective_booths = _resolve_scoped_booth_ids(
        db, allowed_booths=allowed_booths, constituency_id=constituency_id, booth_id=None
    )

    booth_stmt = (
        select(Booth, Constituency)
        .join(Constituency, Constituency.id == Booth.constituency_id)
        .order_by(Constituency.code, Booth.code)
    )
    if effective_booths is not None:
        if not effective_booths:
            empty_overview = ConstituencyOperationsOverviewOut(
                generated_at=now,
                constituency_id=constituency_id,
                state_name=state_name or "All States",
                registered_booths=0,
                assigned_booths=0,
                unassigned_booths=0,
                booths_with_activity=0,
                interviews_started=0,
                submitted_interviews=0,
                draft_interviews=0,
                consent_declined_sessions=0,
                completed_interviews=0,
                visit_1_submitted=0,
                visit_1_completion_pct=None,
                visit_2_submitted=0,
                visit_2_completion_pct=None,
                overall_operational_coverage_pct=None,
                data_freshness_at=None,
            )
            return BoothOperationsRegistryOut(
                overview=empty_overview, items=[], total=0, limit=limit, offset=offset
            )
        booth_stmt = booth_stmt.where(Booth.id.in_(effective_booths))

    booth_pairs = list(db.execute(booth_stmt).all())
    if state_name and state_name.strip().lower() != "all":
        target_state = state_name.strip().lower()
        booth_pairs = [
            (b, c)
            for b, c in booth_pairs
            if _derive_state_name(c.code, c.source_reference).lower() == target_state
        ]

    all_booth_ids = {b.id for b, _ in booth_pairs}

    assignments: list[Assignment] = []
    if all_booth_ids:
        assignments = list(
            db.scalars(
                select(Assignment).where(
                    Assignment.booth_id.in_(all_booth_ids),
                    Assignment.status.notin_(("reassigned", "cancelled")),
                )
            )
        )
    asg_ids = [a.id for a in assignments]

    consents_by_asg: dict[UUID, ConsentDisposition] = {}
    visits_by_asg: dict[UUID, list[Visit]] = {}
    failed_asg_ids: set[UUID] = set()
    if asg_ids:
        for cd in db.scalars(
            select(ConsentDisposition).where(ConsentDisposition.assignment_id.in_(asg_ids))
        ):
            consents_by_asg[cd.assignment_id] = cd
        for v in db.scalars(select(Visit).where(Visit.assignment_id.in_(asg_ids))):
            visits_by_asg.setdefault(v.assignment_id, []).append(v)

        visit_ids = [v.id for vs in visits_by_asg.values() for v in vs]
        visit_to_asg = {v.id: v.assignment_id for vs in visits_by_asg.values() for v in vs}
        if visit_ids:
            failed_vids = set(
                db.scalars(
                    select(AuditEvent.target_id).where(
                        AuditEvent.target_id.in_(visit_ids),
                        AuditEvent.outcome == "failure",
                        AuditEvent.action.like("%validation%"),
                    )
                )
            )
            for fvid in failed_vids:
                if fvid in visit_to_asg:
                    failed_asg_ids.add(visit_to_asg[fvid])

    surveyors_by_booth = _build_booth_surveyor_map(
        db,
        booth_ids=all_booth_ids,
        assignments=assignments,
        include_names=include_surveyor_names,
    )

    asgs_by_booth: dict[UUID, list[Assignment]] = {}
    for a in assignments:
        asgs_by_booth.setdefault(a.booth_id, []).append(a)
    req_v2_map = _survey_requires_v2_map(
        db, {v.survey_version_id for v_list in visits_by_asg.values() for v in v_list}
    )

    electors_total_by_booth: dict[UUID, int] = {}
    electors_not_avail_by_booth: dict[UUID, int] = {}
    if all_booth_ids:
        for bid, avail_st, cnt in db.execute(
            select(
                BoothElector.booth_id,
                BoothElector.availability_status,
                func.count(BoothElector.id),
            )
            .where(BoothElector.booth_id.in_(all_booth_ids))
            .group_by(BoothElector.booth_id, BoothElector.availability_status)
        ).all():
            electors_total_by_booth[bid] = electors_total_by_booth.get(bid, 0) + int(cnt)
            if avail_st == "not_available":
                electors_not_avail_by_booth[bid] = int(cnt)

    rows: list[BoothOperationRowOut] = []
    all_timestamps: list[datetime] = []

    ov_assigned_booths = 0
    ov_booths_with_activity = 0
    ov_interviews_started = 0
    ov_submitted_interviews = 0
    ov_draft_interviews = 0
    ov_consent_declined = 0
    ov_completed_interviews = 0
    ov_v1_submitted = 0
    ov_v2_submitted = 0

    for booth_obj, const_obj in booth_pairs:
        b_asgs = asgs_by_booth.get(booth_obj.id, [])
        b_surveyors = surveyors_by_booth.get(booth_obj.id, [])
        is_assigned_booth = bool(b_surveyors or b_asgs)
        if is_assigned_booth:
            ov_assigned_booths += 1
        if b_asgs:
            ov_booths_with_activity += 1

        interview_states: list[CompletionState] = []
        b_submitted = 0
        b_draft = 0
        b_consent_granted = 0
        b_consent_declined = 0
        b_completed = 0
        b_v1_sub = 0
        b_v1_draft = 0
        b_v2_sub = 0
        b_v2_draft = 0
        b_ts: list[datetime] = []

        for a in b_asgs:
            b_ts.append(a.updated_at)
            cd = consents_by_asg.get(a.id)
            if cd is not None:
                b_ts.append(cd.recorded_at)
                if cd.outcome == "granted":
                    b_consent_granted += 1
                elif cd.outcome == "declined":
                    b_consent_declined += 1
            elif a.status == "declined":
                b_consent_declined += 1

            a_visits = visits_by_asg.get(a.id, [])
            v1 = next((v for v in a_visits if v.visit_number == 1), None)
            v2 = next((v for v in a_visits if v.visit_number == 2), None)
            for v in a_visits:
                b_ts.append(v.last_saved_at)
                if v.submitted_at:
                    b_ts.append(v.submitted_at)

            if v1 is not None:
                if v1.status == "submitted":
                    b_v1_sub += 1
                elif v1.status == "draft":
                    b_v1_draft += 1
            if v2 is not None:
                if v2.status == "submitted":
                    b_v2_sub += 1
                elif v2.status == "draft":
                    b_v2_draft += 1

            st = _classify_interview_state(
                a.status,
                cd.outcome if cd else None,
                v1,
                v2,
                has_validation_failure=(a.id in failed_asg_ids),
                v1_requires_visit_2=req_v2_map.get(v1.survey_version_id, True) if v1 else True,
            )
            interview_states.append(st)

            if st == "COMPLETED":
                b_completed += 1
            if (v1 and v1.status == "submitted") or (v2 and v2.status == "submitted"):
                b_submitted += 1
            if st == "DRAFT":
                b_draft += 1

        ov_interviews_started += len(b_asgs)
        ov_submitted_interviews += b_submitted
        ov_draft_interviews += b_draft
        ov_consent_declined += b_consent_declined
        ov_completed_interviews += b_completed
        ov_v1_submitted += b_v1_sub
        ov_v2_submitted += b_v2_sub

        last_act = max(b_ts) if b_ts else None
        if last_act is not None:
            all_timestamps.append(last_act)

        if b_v1_sub > 0:
            v1_label = f"{b_v1_sub} Submitted" + (f" · {b_v1_draft} Draft" if b_v1_draft else "")
        elif b_v1_draft > 0:
            v1_label = f"{b_v1_draft} Draft"
        else:
            v1_label = "Not Started"

        if b_v2_sub > 0:
            v2_label = f"{b_v2_sub} Submitted" + (f" · {b_v2_draft} Draft" if b_v2_draft else "")
        elif b_v2_draft > 0:
            v2_label = f"{b_v2_draft} Draft"
        elif b_v1_sub > 0:
            v2_label = "Pending"
        else:
            v2_label = "Not Started"

        booth_state = _classify_booth_state(
            interview_states, has_assigned_surveyor=bool(b_surveyors)
        )
        b_state_name = _derive_state_name(const_obj.code, const_obj.source_reference)
        meta_ver = _derive_metadata_verification(booth_obj.source_reference)

        b_total_electors = electors_total_by_booth.get(booth_obj.id, 0)
        b_not_avail = electors_not_avail_by_booth.get(booth_obj.id, 0)
        b_pending_electors = max(
            0, b_total_electors - b_completed - b_consent_declined - b_not_avail
        )

        rows.append(
            BoothOperationRowOut(
                booth_id=booth_obj.id,
                booth_code=booth_obj.code,
                booth_name=booth_obj.display_name,
                booth_short=format_short_booth_address(booth_obj.code, booth_obj.display_name),
                constituency_id=const_obj.id,
                constituency_code=const_obj.code,
                constituency_name=const_obj.name,
                state_name=b_state_name,
                status=booth_obj.status,
                assigned_surveyors=b_surveyors if include_surveyor_names else [],
                assigned_surveyor_count=len(b_surveyors),
                total_electors=b_total_electors,
                pending_electors=b_pending_electors,
                not_available_electors=b_not_avail,
                interview_count=len(b_asgs),
                submitted_interviews=b_submitted,
                draft_interviews=b_draft,
                consent_granted=b_consent_granted,
                consent_declined=b_consent_declined,
                completed_interviews=b_completed,
                visit_1_submitted=b_v1_sub,
                visit_1_draft=b_v1_draft,
                visit_1_status=v1_label,
                visit_2_submitted=b_v2_sub,
                visit_2_draft=b_v2_draft,
                visit_2_status=v2_label,
                completion_state=booth_state,
                metadata_verification=meta_ver,  # type: ignore[arg-type]
                source_reference=booth_obj.source_reference,
                coordinate_availability="UNAVAILABLE",
                last_activity_at=last_act,
            )
        )

    registered_booths = len(booth_pairs)
    unassigned_booths = max(0, registered_booths - ov_assigned_booths)

    selected_const = (
        booth_pairs[0][1]
        if constituency_id is not None and booth_pairs
        else (
            booth_pairs[0][1] if len({c.id for _, c in booth_pairs}) == 1 and booth_pairs else None
        )
    )
    verified_elector_ref: VerifiedElectorSummaryRefOut | None = None
    if selected_const is not None:
        es_row = db.scalar(
            select(ConstituencyElectorSummary)
            .where(
                ConstituencyElectorSummary.constituency_id == selected_const.id,
                ConstituencyElectorSummary.verification_status == "verified",
            )
            .order_by(
                ConstituencyElectorSummary.roll_year.desc(),
                ConstituencyElectorSummary.created_at.desc(),
            )
        )
        if es_row is not None:
            verified_elector_ref = VerifiedElectorSummaryRefOut(
                roll_year=es_row.roll_year,
                roll_type=es_row.roll_type,
                total_electors=es_row.total_electors,
                male_electors=es_row.male_electors,
                female_electors=es_row.female_electors,
                third_gender_electors=es_row.third_gender_electors,
                publisher=es_row.publisher,
                verification_status=es_row.verification_status,
            )

    overview = ConstituencyOperationsOverviewOut(
        generated_at=now,
        constituency_id=selected_const.id if selected_const else constituency_id,
        constituency_code=selected_const.code if selected_const else None,
        constituency_name=selected_const.name
        if selected_const
        else "All Authorised Constituencies",
        state_name=(
            _derive_state_name(selected_const.code, selected_const.source_reference)
            if selected_const
            else (state_name or "All States")
        ),
        registered_booths=registered_booths,
        assigned_booths=ov_assigned_booths,
        unassigned_booths=unassigned_booths,
        booths_with_activity=ov_booths_with_activity,
        interviews_started=ov_interviews_started,
        submitted_interviews=ov_submitted_interviews,
        draft_interviews=ov_draft_interviews,
        consent_declined_sessions=ov_consent_declined,
        completed_interviews=ov_completed_interviews,
        visit_1_submitted=ov_v1_submitted,
        visit_1_completion_pct=_pct(ov_v1_submitted, ov_interviews_started),
        visit_2_submitted=ov_v2_submitted,
        visit_2_completion_pct=_pct(ov_v2_submitted, ov_interviews_started),
        overall_operational_coverage_pct=_pct(ov_assigned_booths, registered_booths),
        verified_elector_summary=verified_elector_ref,
        data_freshness_at=max(all_timestamps) if all_timestamps else None,
        active_workflow_mode=_active_workflow_mode(db),  # type: ignore[arg-type]
    )

    # Server-side filtering on rows
    filtered = rows
    if search and search.strip():
        needle = search.strip().lower()
        filtered = [
            r
            for r in filtered
            if needle in r.booth_code.lower()
            or needle in r.booth_name.lower()
            or needle in r.constituency_code.lower()
            or needle in r.constituency_name.lower()
            or any(needle in s.lower() for s in r.assigned_surveyors)
        ]
    if completion_state and completion_state.strip().upper() != "ALL":
        target_cs = completion_state.strip().upper()
        filtered = [r for r in filtered if r.completion_state == target_cs]
    if assigned_filter == "assigned":
        filtered = [r for r in filtered if r.assigned_surveyor_count > 0 or r.interview_count > 0]
    elif assigned_filter == "unassigned":
        filtered = [
            r for r in filtered if r.assigned_surveyor_count == 0 and r.interview_count == 0
        ]

    # Server-side sorting
    reverse = sort_dir.lower() == "desc"
    sort_keys = {
        "booth_code": lambda r: (r.constituency_code, r.booth_code),
        "booth_name": lambda r: r.booth_name.lower(),
        "interviews": lambda r: (r.interview_count, r.booth_code),
        "visit_1": lambda r: (r.visit_1_submitted, r.visit_1_draft, r.booth_code),
        "visit_2": lambda r: (r.visit_2_submitted, r.visit_2_draft, r.booth_code),
        "completion_state": lambda r: (r.completion_state, r.booth_code),
        "last_activity": lambda r: (
            r.last_activity_at.timestamp() if r.last_activity_at else -1.0,
            r.booth_code,
        ),
    }
    key_fn = sort_keys.get(sort_by, sort_keys["booth_code"])
    filtered.sort(key=key_fn, reverse=reverse)

    total = len(filtered)
    paged = filtered[offset : offset + limit]

    return BoothOperationsRegistryOut(
        overview=overview,
        items=paged,
        total=total,
        limit=limit,
        offset=offset,
    )


def get_booth_operation_detail(
    db: Session,
    *,
    booth_id: UUID,
    allowed_booths: set[UUID] | None,
    include_surveyor_names: bool,
) -> BoothOperationDetailOut:
    if allowed_booths is not None and booth_id not in allowed_booths:
        raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found.")

    booth = db.get(Booth, booth_id)
    if booth is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found.")
    constituency = db.get(Constituency, booth.constituency_id)
    if constituency is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Constituency not found.")

    assignments = list(
        db.scalars(
            select(Assignment)
            .where(
                Assignment.booth_id == booth.id,
                Assignment.status.notin_(("reassigned", "cancelled")),
            )
            .order_by(Assignment.updated_at.desc())
        )
    )
    asg_ids = [a.id for a in assignments]
    ref_ids = {a.household_reference_id for a in assignments}
    elector_ids = {a.elector_id for a in assignments if a.elector_id is not None}
    electors_by_id = (
        {e.id: e for e in db.scalars(select(BoothElector).where(BoothElector.id.in_(elector_ids)))}
        if elector_ids
        else {}
    )
    refs_by_id = (
        {
            r.id: r
            for r in db.scalars(
                select(HouseholdReference).where(HouseholdReference.id.in_(ref_ids))
            )
        }
        if ref_ids
        else {}
    )
    consents_by_asg = (
        {
            c.assignment_id: c
            for c in db.scalars(
                select(ConsentDisposition).where(ConsentDisposition.assignment_id.in_(asg_ids))
            )
        }
        if asg_ids
        else {}
    )
    visits_by_asg: dict[UUID, list[Visit]] = {}
    sv_ids: set[UUID] = set()
    if asg_ids:
        for v in db.scalars(select(Visit).where(Visit.assignment_id.in_(asg_ids))):
            visits_by_asg.setdefault(v.assignment_id, []).append(v)
            sv_ids.add(v.survey_version_id)

    sv_by_id = (
        {sv.id: sv for sv in db.scalars(select(SurveyVersion).where(SurveyVersion.id.in_(sv_ids)))}
        if sv_ids
        else {}
    )

    surveyors = _build_booth_surveyor_map(
        db,
        booth_ids={booth.id},
        assignments=assignments,
        include_names=include_surveyor_names,
    ).get(booth.id, [])

    interviews: list[BoothInterviewItemOut] = []
    interview_states: list[CompletionState] = []
    all_ts: list[datetime] = []

    started_cnt = len(assignments)
    req_v2_map = _survey_requires_v2_map(
        db, {v.survey_version_id for v_list in visits_by_asg.values() for v in v_list}
    )
    submitted_cnt = 0
    pending_cnt = 0
    declined_cnt = 0
    draft_cnt = 0
    completed_cnt = 0
    v1_sub_cnt = 0
    v2_sub_cnt = 0

    for a in assignments:
        ref = refs_by_id.get(a.household_reference_id)
        if ref is None:
            continue
        cd = consents_by_asg.get(a.id)
        a_visits = visits_by_asg.get(a.id, [])
        v1 = next((v for v in a_visits if v.visit_number == 1), None)
        v2 = next((v for v in a_visits if v.visit_number == 2), None)

        consent_status = (
            cd.outcome if cd is not None else ("declined" if a.status == "declined" else "pending")
        )
        v1_state = (
            "SUBMITTED"
            if (v1 and v1.status == "submitted")
            else ("DRAFT" if (v1 and v1.status == "draft") else "NOT_STARTED")
        )
        v2_state = (
            "SUBMITTED"
            if (v2 and v2.status == "submitted")
            else ("DRAFT" if (v2 and v2.status == "draft") else "NOT_STARTED")
        )

        st = _classify_interview_state(
            a.status,
            cd.outcome if cd else None,
            v1,
            v2,
            v1_requires_visit_2=req_v2_map.get(v1.survey_version_id, True) if v1 else True,
        )
        interview_states.append(st)

        if st == "COMPLETED":
            completed_cnt += 1
        if st == "CONSENT_DECLINED":
            declined_cnt += 1
        if st == "DRAFT":
            draft_cnt += 1
        if v1_state == "SUBMITTED" or v2_state == "SUBMITTED":
            submitted_cnt += 1
        if st in ("NOT_STARTED", "CONSENT_GRANTED", "IN_PROGRESS", "VISIT_2_PENDING"):
            pending_cnt += 1
        if v1_state == "SUBMITTED":
            v1_sub_cnt += 1
        if v2_state == "SUBMITTED":
            v2_sub_cnt += 1

        latest_visit = v2 or v1
        sv = sv_by_id.get(latest_visit.survey_version_id) if latest_visit else None

        item_ts = [a.updated_at]
        if cd:
            item_ts.append(cd.recorded_at)
        for v in a_visits:
            item_ts.append(v.last_saved_at)
            if v.submitted_at:
                item_ts.append(v.submitted_at)
        last_item_ts = max(item_ts)
        all_ts.append(last_item_ts)

        submitted_dates = [v.submitted_at for v in a_visits if v.submitted_at is not None]
        latest_submitted_at = max(submitted_dates) if submitted_dates else None

        if st == "COMPLETED":
            sub_status = (
                "Completed (V1 & V2)"
                if (v2 and v2.status == "submitted")
                else "Completed (Single Visit)"
            )
        elif st == "CONSENT_DECLINED":
            sub_status = "Consent Declined"
        elif st == "VISIT_2_PENDING":
            sub_status = "Visit 1 Submitted"
        elif st == "DRAFT":
            sub_status = f"Visit {latest_visit.visit_number} Draft" if latest_visit else "Draft"
        elif st == "CONSENT_GRANTED":
            sub_status = "Consent Granted"
        else:
            sub_status = "Not Started"

        el = electors_by_id.get(a.elector_id) if a.elector_id is not None else None
        interviews.append(
            BoothInterviewItemOut(
                assignment_id=a.id,
                household_reference_id=ref.id,
                reference_code=ref.reference_code,
                elector_id=el.id if el else None,
                elector_serial=el.serial_number if el else None,
                elector_name=format_voter_name(el.full_name) if el else None,
                elector_address=el.address if el else None,
                short_address=(
                    format_short_elector_address(el.house_no, el.section_name, el.address)
                    if el
                    else None
                ),
                is_synthetic=bool(ref.is_synthetic),
                assignment_status=a.status,
                questionnaire_code=sv.code if sv else None,
                questionnaire_title=sv.title if sv else None,
                questionnaire_version=sv.version_number if sv else None,
                consent_status=consent_status,  # type: ignore[arg-type]
                consent_recorded_at=cd.recorded_at if cd else None,
                visit_1_id=v1.id if v1 else None,
                visit_1_state=v1_state,  # type: ignore[arg-type]
                visit_2_id=v2.id if v2 else None,
                visit_2_state=v2_state,  # type: ignore[arg-type]
                submission_status=sub_status,
                completion_state=st,
                latest_visit_id=latest_visit.id if latest_visit else None,
                submitted_at=latest_submitted_at,
                last_activity_at=last_item_ts,
            )
        )

    meta_ver = _derive_metadata_verification(booth.source_reference)
    geo_ver = (
        "VERIFIED_OFFICIAL_REGISTRY"
        if meta_ver == "VERIFIED"
        else ("SYNTHETIC_FIXTURE" if meta_ver == "SYNTHETIC" else "UNVERIFIED")
    )

    return BoothOperationDetailOut(
        booth_id=booth.id,
        booth_code=booth.code,
        booth_name=booth.display_name,
        booth_short=format_short_booth_address(booth.code, booth.display_name),
        constituency_id=constituency.id,
        constituency_code=constituency.code,
        constituency_name=constituency.name,
        state_name=_derive_state_name(constituency.code, constituency.source_reference),
        status=booth.status,
        source_reference=booth.source_reference,
        metadata_verification=meta_ver,  # type: ignore[arg-type]
        geography_verification=geo_ver,
        coordinate_availability="UNAVAILABLE",
        assigned_surveyors=surveyors if include_surveyor_names else [],
        assigned_surveyor_count=len(surveyors),
        completion_state=_classify_booth_state(
            interview_states, has_assigned_surveyor=bool(surveyors)
        ),
        last_activity_at=max(all_ts) if all_ts else None,
        analytics=BoothOperationAnalyticsOut(
            started=started_cnt,
            submitted=submitted_cnt,
            pending=pending_cnt,
            declined=declined_cnt,
            draft=draft_cnt,
            completed=completed_cnt,
            visit_1_submitted=v1_sub_cnt,
            visit_2_submitted=v2_sub_cnt,
            visit_1_completion_pct=_pct(v1_sub_cnt, started_cnt),
            visit_2_completion_pct=_pct(v2_sub_cnt, started_cnt),
        ),
        interviews=interviews,
    )


def get_interview_operation_detail(
    db: Session,
    *,
    assignment_id: UUID,
    allowed_booths: set[UUID] | None,
) -> InterviewOperationDetailOut:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise AppError(404, "INTERVIEW_NOT_FOUND", "Interview record not found.")
    if allowed_booths is not None and assignment.booth_id not in allowed_booths:
        raise AppError(404, "INTERVIEW_NOT_FOUND", "Interview record not found.")

    ref = db.get(HouseholdReference, assignment.household_reference_id)
    booth = db.get(Booth, assignment.booth_id)
    constituency = db.get(Constituency, booth.constituency_id) if booth else None
    if ref is None or booth is None or constituency is None:
        raise AppError(404, "INTERVIEW_NOT_FOUND", "Interview metadata is incomplete.")

    cd = db.scalar(
        select(ConsentDisposition).where(ConsentDisposition.assignment_id == assignment.id)
    )
    cv = db.get(ConsentVersion, cd.consent_version_id) if cd is not None else None

    visits = list(
        db.scalars(
            select(Visit)
            .where(Visit.assignment_id == assignment.id)
            .options(selectinload(Visit.responses).selectinload(Response.selected_options))
            .order_by(Visit.visit_number.asc())
        )
    )

    visit_details: list[InterviewVisitDetailOut] = []
    for visit in visits:
        sv = db.scalar(
            select(SurveyVersion)
            .where(SurveyVersion.id == visit.survey_version_id)
            .options(selectinload(SurveyVersion.questions).selectinload(Question.options))
        )
        if sv is None:
            continue
        allowed_stages = _allowed_stages_for_visit(visit.visit_number)
        stage_questions = sorted(
            [q for q in sv.questions if q.visit_stage in allowed_stages],
            key=lambda q: q.display_order,
        )
        resp_by_q = {r.question_id: r for r in visit.responses}
        answer_items: list[OperationsAnswerItemOut] = []
        req_cnt = 0
        req_ans = 0
        ans_cnt = 0
        for q in stage_questions:
            if q.is_required:
                req_cnt += 1
            resp = resp_by_q.get(q.id)
            if _has_complete_answer(q, resp):
                ans_cnt += 1
                if q.is_required:
                    req_ans += 1
            opt_map = {o.id: o.option_label for o in q.options}
            selected_labels = (
                [opt_map[so.option_id] for so in resp.selected_options if so.option_id in opt_map]
                if resp
                else []
            )
            answer_items.append(
                OperationsAnswerItemOut(
                    question_id=q.id,
                    question_key=q.question_key,
                    prompt_text=q.prompt_text,
                    question_type=q.question_type,
                    visit_stage=q.visit_stage,
                    display_order=q.display_order,
                    is_required=q.is_required,
                    selected_option_labels=selected_labels,
                    yes_no_value=resp.yes_no_value if resp else None,
                    numeric_value=resp.numeric_value if resp else None,
                    text_value=resp.text_value if resp else None,
                )
            )
        val_status = (
            "valid_complete"
            if visit.status == "submitted" and req_ans >= req_cnt
            else "incomplete_draft"
        )
        visit_details.append(
            InterviewVisitDetailOut(
                visit_id=visit.id,
                visit_number=visit.visit_number,
                status=visit.status,
                survey_version_id=sv.id,
                survey_code=sv.code,
                survey_title=sv.title,
                survey_version_number=sv.version_number,
                version_lock=visit.version_lock,
                idempotency_key_present=bool(visit.idempotency_key),
                started_at=visit.started_at,
                last_saved_at=visit.last_saved_at,
                submitted_at=visit.submitted_at,
                validation_status=val_status,
                answered_count=ans_cnt,
                required_count=req_cnt,
                answers=answer_items,
            )
        )

    v1 = next((v for v in visits if v.visit_number == 1), None)
    v2 = next((v for v in visits if v.visit_number == 2), None)
    completion_state = _classify_interview_state(
        assignment.status, cd.outcome if cd else None, v1, v2
    )
    consent_status = (
        cd.outcome
        if cd is not None
        else ("declined" if assignment.status == "declined" else "pending")
    )

    target_ids: list[UUID] = [assignment.id, ref.id] + [v.id for v in visits]
    if cd is not None:
        target_ids.append(cd.id)
    audit_rows = list(
        db.scalars(
            select(AuditEvent)
            .where(AuditEvent.target_id.in_(target_ids))
            .order_by(AuditEvent.occurred_at.asc())
        )
    )

    submitted_dates = [v.submitted_at for v in visits if v.submitted_at is not None]

    el_det = (
        db.get(BoothElector, assignment.elector_id) if assignment.elector_id is not None else None
    )
    return InterviewOperationDetailOut(
        assignment_id=assignment.id,
        household_reference_id=ref.id,
        reference_code=ref.reference_code,
        elector_id=el_det.id if el_det else None,
        elector_serial=el_det.serial_number if el_det else None,
        elector_name=format_voter_name(el_det.full_name) if el_det else None,
        elector_address=el_det.address if el_det else None,
        short_address=(
            format_short_elector_address(el_det.house_no, el_det.section_name, el_det.address)
            if el_det
            else None
        ),
        is_synthetic=bool(ref.is_synthetic),
        constituency_id=constituency.id,
        constituency_code=constituency.code,
        constituency_name=constituency.name,
        state_name=_derive_state_name(constituency.code, constituency.source_reference),
        booth_id=booth.id,
        booth_code=booth.code,
        booth_name=booth.display_name,
        booth_short=format_short_booth_address(booth.code, booth.display_name),
        assignment_status=assignment.status,
        completion_state=completion_state,
        consent_status=consent_status,  # type: ignore[arg-type]
        consent_version=cv.version if cv else None,
        consent_recorded_at=cd.recorded_at if cd else None,
        latest_submitted_at=max(submitted_dates) if submitted_dates else None,
        visits=visit_details,
        audit_history=[
            OperationsAuditItemOut(
                id=ev.id,
                action=ev.action,
                target_type=ev.target_type,
                target_id=ev.target_id,
                outcome=ev.outcome,
                request_id=ev.request_id,
                created_at=ev.occurred_at,
            )
            for ev in audit_rows
        ],
    )
