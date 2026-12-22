from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from mapu_api.core.database import get_db
from mapu_api.core.errors import AppError, get_request_id
from mapu_api.modules.access_control.dependencies import require_permission
from mapu_api.modules.access_control.policy import (
    PERM_SURVEYS_MANAGE,
    PERM_SURVEYS_PUBLISH,
    PERM_SURVEYS_READ,
)
from mapu_api.modules.identity.dependencies import AuthContext
from mapu_api.modules.questionnaires.models import Question, SurveyVersion
from mapu_api.modules.questionnaires.schemas import (
    QuestionnaireValidationOut,
    SurveyVersionCreateRequest,
    SurveyVersionDetailOut,
    SurveyVersionSummaryOut,
    SurveyVersionUpdateRequest,
    WorkflowConfigOut,
)
from mapu_api.modules.questionnaires.service import (
    clone_version_to_draft,
    create_draft_version,
    load_survey_version_detail,
    publish_version,
    submit_for_review,
    update_draft_version,
    validate_existing_version,
)
from mapu_api.modules.questionnaires.templates import (
    build_mandrem_community_research_template,
    build_mandrem_v4_revised_template,
)
from mapu_api.modules.questionnaires.workflow import derive_workflow_config

router = APIRouter(prefix="/questionnaires", tags=["Questionnaires"])


def _workflow_out(sv: SurveyVersion) -> WorkflowConfigOut:
    wf = derive_workflow_config(sv.questions)
    return WorkflowConfigOut(
        workflow_mode=wf.workflow_mode,
        visit_count=wf.visit_count,
        active_visit_stage=wf.active_visit_stage,
        required_visit_stages=wf.required_visit_stages,
        requires_visit_2=wf.requires_visit_2,
        final_submission_stage=wf.final_submission_stage,
    )


def _to_detail(sv: SurveyVersion) -> SurveyVersionDetailOut:
    return SurveyVersionDetailOut(
        id=sv.id,
        code=sv.code,
        version_number=sv.version_number,
        title=sv.title,
        description=sv.description,
        status=sv.status,
        created_by=sv.created_by,
        submitted_for_review_at=sv.submitted_for_review_at,
        published_by=sv.published_by,
        published_at=sv.published_at,
        created_at=sv.created_at,
        updated_at=sv.updated_at,
        question_count=len(sv.questions),
        workflow=_workflow_out(sv),
        questions=sv.questions,  # type: ignore[arg-type]
    )


@router.get("", response_model=list[SurveyVersionSummaryOut])
def list_questionnaires(
    status: str | None = Query(default=None),
    auth: AuthContext = Depends(require_permission(PERM_SURVEYS_READ)),
    db: Session = Depends(get_db),
) -> list[SurveyVersionSummaryOut]:
    stmt = select(SurveyVersion).options(selectinload(SurveyVersion.questions))
    if PERM_SURVEYS_MANAGE not in auth.permissions:
        stmt = stmt.where(SurveyVersion.status.in_(("published", "retired")))
    elif status:
        stmt = stmt.where(SurveyVersion.status == status)
    rows = list(db.scalars(stmt.order_by(SurveyVersion.code, SurveyVersion.version_number.desc())))
    return [
        SurveyVersionSummaryOut(
            id=sv.id,
            code=sv.code,
            version_number=sv.version_number,
            title=sv.title,
            description=sv.description,
            status=sv.status,
            created_by=sv.created_by,
            submitted_for_review_at=sv.submitted_for_review_at,
            published_by=sv.published_by,
            published_at=sv.published_at,
            created_at=sv.created_at,
            updated_at=sv.updated_at,
            question_count=len(sv.questions),
            workflow=_workflow_out(sv),
        )
        for sv in rows
    ]


@router.get("/templates/mandrem-community-research", response_model=SurveyVersionCreateRequest)
def get_mandrem_template(
    _auth: AuthContext = Depends(require_permission(PERM_SURVEYS_MANAGE)),
) -> SurveyVersionCreateRequest:
    return build_mandrem_community_research_template()


@router.get("/templates/mandrem-revised-single-visit", response_model=SurveyVersionCreateRequest)
def get_mandrem_revised_template(
    _auth: AuthContext = Depends(require_permission(PERM_SURVEYS_MANAGE)),
) -> SurveyVersionCreateRequest:
    return build_mandrem_v4_revised_template()


@router.get("/active", response_model=SurveyVersionDetailOut)
def get_active_questionnaire(
    _auth: AuthContext = Depends(require_permission(PERM_SURVEYS_READ)),
    db: Session = Depends(get_db),
) -> SurveyVersionDetailOut:
    sv = db.scalar(
        select(SurveyVersion)
        .where(SurveyVersion.status == "published")
        .order_by(SurveyVersion.published_at.desc())
        .options(selectinload(SurveyVersion.questions).selectinload(Question.options))
    )
    if sv is None:
        raise AppError(404, "NO_ACTIVE_QUESTIONNAIRE", "No published questionnaire is active.")
    return _to_detail(sv)


@router.post("", response_model=SurveyVersionDetailOut, status_code=201)
def create_questionnaire_draft(
    payload: SurveyVersionCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_SURVEYS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyVersionDetailOut:
    sv = create_draft_version(
        db,
        actor_user_id=auth.user.id,
        code=payload.code,
        title=payload.title,
        description=payload.description,
        questions=payload.questions,
        request_id=get_request_id(request),
    )
    return _to_detail(sv)


@router.get("/{version_id}", response_model=SurveyVersionDetailOut)
def get_questionnaire_detail(
    version_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_SURVEYS_READ)),
    db: Session = Depends(get_db),
) -> SurveyVersionDetailOut:
    sv = load_survey_version_detail(db, version_id)
    if sv.status in ("draft", "in_review") and PERM_SURVEYS_MANAGE not in auth.permissions:
        raise AppError(403, "FORBIDDEN", "Draft questionnaires are not accessible.")
    return _to_detail(sv)


@router.put("/{version_id}", response_model=SurveyVersionDetailOut)
def update_questionnaire_draft(
    version_id: UUID,
    payload: SurveyVersionUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_SURVEYS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyVersionDetailOut:
    sv = update_draft_version(
        db,
        actor_user_id=auth.user.id,
        version_id=version_id,
        title=payload.title,
        description=payload.description,
        questions=payload.questions,
        request_id=get_request_id(request),
    )
    return _to_detail(sv)


@router.post("/{version_id}/validate", response_model=QuestionnaireValidationOut)
def validate_questionnaire(
    version_id: UUID,
    _auth: AuthContext = Depends(require_permission(PERM_SURVEYS_MANAGE)),
    db: Session = Depends(get_db),
) -> QuestionnaireValidationOut:
    sv = load_survey_version_detail(db, version_id)
    errors, warnings = validate_existing_version(sv)
    return QuestionnaireValidationOut(valid=not errors, errors=errors, warnings=warnings)


@router.post("/{version_id}/submit-review", response_model=SurveyVersionDetailOut)
def submit_questionnaire_review(
    version_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_SURVEYS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyVersionDetailOut:
    sv = submit_for_review(
        db,
        actor_user_id=auth.user.id,
        version_id=version_id,
        request_id=get_request_id(request),
    )
    return _to_detail(sv)


@router.post("/{version_id}/publish", response_model=SurveyVersionDetailOut)
def publish_questionnaire(
    version_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_SURVEYS_PUBLISH)),
    db: Session = Depends(get_db),
) -> SurveyVersionDetailOut:
    sv = publish_version(
        db,
        actor_user_id=auth.user.id,
        version_id=version_id,
        request_id=get_request_id(request),
    )
    return _to_detail(sv)


@router.post("/{version_id}/clone", response_model=SurveyVersionDetailOut, status_code=201)
def clone_questionnaire(
    version_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_SURVEYS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyVersionDetailOut:
    sv = clone_version_to_draft(
        db,
        actor_user_id=auth.user.id,
        source_version_id=version_id,
        request_id=get_request_id(request),
    )
    return _to_detail(sv)
