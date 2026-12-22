from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from mapu_api.core.errors import AppError
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.questionnaires.models import (
    Question,
    QuestionOption,
    SurveyVersion,
)
from mapu_api.modules.questionnaires.schemas import QuestionIn


def load_survey_version_detail(db: Session, version_id: UUID) -> SurveyVersion:
    sv = db.scalar(
        select(SurveyVersion)
        .where(SurveyVersion.id == version_id)
        .options(selectinload(SurveyVersion.questions).selectinload(Question.options))
    )
    if sv is None:
        raise AppError(404, "SURVEY_VERSION_NOT_FOUND", "Questionnaire version not found.")
    return sv


def validate_questions_payload(questions: list[QuestionIn]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if not questions:
        errors.append("Questionnaire must contain at least one question.")
        return errors, warnings

    if len(questions) < 10 or len(questions) > 15:
        warnings.append(
            f"Approved pilot guidance recommends 10-15 questions (currently {len(questions)})."
        )

    seen_keys: set[str] = set()
    seen_orders: set[int] = set()
    for q in questions:
        key = q.question_key.strip()
        if key in seen_keys:
            errors.append(f"Duplicate question_key: {key}")
        seen_keys.add(key)

        if q.display_order in seen_orders:
            errors.append(f"Duplicate question display_order: {q.display_order}")
        seen_orders.add(q.display_order)

        if q.question_type in ("single_choice", "multiple_choice"):
            if len(q.options) < 2:
                errors.append(f"Question '{key}' ({q.question_type}) must have at least 2 options.")
            opt_codes: set[str] = set()
            opt_orders: set[int] = set()
            for opt in q.options:
                oc = opt.option_code.strip()
                if oc in opt_codes:
                    errors.append(f"Question '{key}' has duplicate option_code: {oc}")
                opt_codes.add(oc)
                if opt.display_order in opt_orders:
                    errors.append(
                        f"Question '{key}' has duplicate option display_order: {opt.display_order}"
                    )
                opt_orders.add(opt.display_order)
        else:
            if q.options:
                errors.append(
                    f"Question '{key}' ({q.question_type}) must not define choice options."
                )

    questions_by_key = {q.question_key.strip(): q for q in questions}
    for q in questions:
        key = q.question_key.strip()
        rules = q.validation_rules or {}
        if "must_differ_from" in rules:
            target_key = str(rules["must_differ_from"]).strip()
            if not target_key or target_key == key:
                errors.append(
                    f"Question '{key}' has invalid must_differ_from target '{target_key}'."
                )
            elif target_key not in questions_by_key:
                errors.append(
                    f"Question '{key}' references unknown must_differ_from key '{target_key}'."
                )
            elif q.question_type != "single_choice":
                errors.append(f"Question '{key}' must be single_choice to use must_differ_from.")
        if "min_selections" in rules:
            min_sel = rules["min_selections"]
            if not isinstance(min_sel, int) or min_sel < 1:
                errors.append(f"Question '{key}' min_selections must be a positive integer.")

    return errors, warnings


def validate_existing_version(sv: SurveyVersion) -> tuple[list[str], list[str]]:
    q_inputs = [
        QuestionIn(
            question_key=q.question_key,
            prompt_text=q.prompt_text,
            question_type=q.question_type,  # type: ignore[arg-type]
            visit_stage=q.visit_stage,  # type: ignore[arg-type]
            display_order=q.display_order,
            is_required=q.is_required,
            validation_rules=q.validation_rules,
            options=[
                {
                    "option_code": o.option_code,
                    "option_label": o.option_label,
                    "display_order": o.display_order,
                }
                for o in q.options
            ],
        )
        for q in sv.questions
    ]
    return validate_questions_payload(q_inputs)


def _apply_questions(sv: SurveyVersion, questions: list[QuestionIn]) -> None:
    sv.questions.clear()
    for q_in in questions:
        q = Question(
            question_key=q_in.question_key.strip(),
            prompt_text=q_in.prompt_text.strip(),
            question_type=q_in.question_type,
            visit_stage=q_in.visit_stage,
            display_order=q_in.display_order,
            is_required=q_in.is_required,
            validation_rules=q_in.validation_rules,
        )
        for opt_in in q_in.options:
            q.options.append(
                QuestionOption(
                    option_code=opt_in.option_code.strip(),
                    option_label=opt_in.option_label.strip(),
                    display_order=opt_in.display_order,
                )
            )
        sv.questions.append(q)


def create_draft_version(
    db: Session,
    *,
    actor_user_id: UUID,
    code: str,
    title: str,
    description: str | None,
    questions: list[QuestionIn],
    request_id: str,
) -> SurveyVersion:
    norm_code = code.strip().upper()
    if questions:
        errors, _ = validate_questions_payload(questions)
        if errors:
            raise AppError(422, "INVALID_QUESTIONNAIRE", "Questionnaire validation failed.", errors)

    max_ver = db.scalar(
        select(func.coalesce(func.max(SurveyVersion.version_number), 0)).where(
            SurveyVersion.code == norm_code
        )
    )
    sv = SurveyVersion(
        code=norm_code,
        version_number=int(max_ver or 0) + 1,
        title=title.strip(),
        description=description.strip() if description else None,
        status="draft",
        created_by=actor_user_id,
    )
    _apply_questions(sv, questions)
    db.add(sv)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="questionnaire.draft_created",
        target_type="survey_version",
        target_id=sv.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return load_survey_version_detail(db, sv.id)


def update_draft_version(
    db: Session,
    *,
    actor_user_id: UUID,
    version_id: UUID,
    title: str,
    description: str | None,
    questions: list[QuestionIn],
    request_id: str,
) -> SurveyVersion:
    sv = load_survey_version_detail(db, version_id)
    if sv.status != "draft":
        raise AppError(
            409,
            "VERSION_IMMUTABLE",
            f"Cannot modify questionnaire in '{sv.status}' status. Create a new draft revision.",
        )
    if questions:
        errors, _ = validate_questions_payload(questions)
        if errors:
            raise AppError(422, "INVALID_QUESTIONNAIRE", "Questionnaire validation failed.", errors)

    sv.title = title.strip()
    sv.description = description.strip() if description else None
    _apply_questions(sv, questions)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="questionnaire.draft_updated",
        target_type="survey_version",
        target_id=sv.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return load_survey_version_detail(db, sv.id)


def submit_for_review(
    db: Session,
    *,
    actor_user_id: UUID,
    version_id: UUID,
    request_id: str,
) -> SurveyVersion:
    sv = load_survey_version_detail(db, version_id)
    if sv.status != "draft":
        raise AppError(409, "INVALID_STATE_TRANSITION", "Only draft versions can be submitted.")
    errors, _ = validate_existing_version(sv)
    if errors:
        raise AppError(422, "INVALID_QUESTIONNAIRE", "Questionnaire validation failed.", errors)
    sv.status = "in_review"
    sv.submitted_for_review_at = datetime.now(UTC)
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="questionnaire.submitted_for_review",
        target_type="survey_version",
        target_id=sv.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return load_survey_version_detail(db, sv.id)


def publish_version(
    db: Session,
    *,
    actor_user_id: UUID,
    version_id: UUID,
    request_id: str,
) -> SurveyVersion:
    sv = load_survey_version_detail(db, version_id)
    if sv.status not in ("draft", "in_review"):
        raise AppError(
            409,
            "VERSION_IMMUTABLE",
            f"Cannot publish questionnaire in '{sv.status}' status.",
        )
    errors, _ = validate_existing_version(sv)
    if errors:
        raise AppError(422, "INVALID_QUESTIONNAIRE", "Questionnaire validation failed.", errors)

    # Retire any previously published version of the same instrument code
    prev_published = list(
        db.scalars(
            select(SurveyVersion).where(
                SurveyVersion.code == sv.code,
                SurveyVersion.status == "published",
                SurveyVersion.id != sv.id,
            )
        )
    )
    for prev in prev_published:
        prev.status = "retired"

    now = datetime.now(UTC)
    sv.status = "published"
    sv.published_by = actor_user_id
    sv.published_at = now
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="questionnaire.published",
        target_type="survey_version",
        target_id=sv.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return load_survey_version_detail(db, sv.id)


def clone_version_to_draft(
    db: Session,
    *,
    actor_user_id: UUID,
    source_version_id: UUID,
    request_id: str,
) -> SurveyVersion:
    src = load_survey_version_detail(db, source_version_id)
    max_ver = db.scalar(
        select(func.coalesce(func.max(SurveyVersion.version_number), 0)).where(
            SurveyVersion.code == src.code
        )
    )
    new_sv = SurveyVersion(
        code=src.code,
        version_number=int(max_ver or 0) + 1,
        title=src.title,
        description=src.description,
        status="draft",
        created_by=actor_user_id,
    )
    for q in src.questions:
        new_q = Question(
            question_key=q.question_key,
            prompt_text=q.prompt_text,
            question_type=q.question_type,
            visit_stage=q.visit_stage,
            display_order=q.display_order,
            is_required=q.is_required,
            validation_rules=q.validation_rules,
        )
        for opt in q.options:
            new_q.options.append(
                QuestionOption(
                    option_code=opt.option_code,
                    option_label=opt.option_label,
                    display_order=opt.display_order,
                )
            )
        new_sv.questions.append(new_q)

    db.add(new_sv)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="questionnaire.cloned",
        target_type="survey_version",
        target_id=new_sv.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return load_survey_version_detail(db, new_sv.id)
