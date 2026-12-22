from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from mapu_api.core.database import get_db
from mapu_api.core.errors import AppError, get_request_id
from mapu_api.modules.access_control.dependencies import (
    get_authorized_constituency_ids,
    require_any_role,
    require_permission,
)
from mapu_api.modules.access_control.policy import (
    PERM_RESEARCH_SUMMARY_MANAGE,
    PERM_RESEARCH_SUMMARY_PUBLISH,
    PERM_RESEARCH_SUMMARY_READ_PUBLISHED,
    ROLE_ADMIN,
    ROLE_AUDITOR,
    ROLE_CANDIDATE,
    ROLE_RESEARCHER,
)
from mapu_api.modules.identity.dependencies import AuthContext
from mapu_api.modules.research_summaries.models import ResearchSummary
from mapu_api.modules.research_summaries.schemas import (
    PublishedResearchSummaryOut,
    ResearchSummaryCreateRequest,
    ResearchSummaryOut,
    ResearchSummaryReviewRequest,
    ResearchSummaryUpdateRequest,
)
from mapu_api.modules.research_summaries.service import (
    create_summary_draft,
    list_authoring_summaries,
    list_published_summaries,
    review_and_publish_summary,
    submit_summary_for_review,
    update_summary_draft,
)

router = APIRouter(prefix="/research-summaries", tags=["Research Summaries"])


@router.get(
    "/published",
    response_model=list[PublishedResearchSummaryOut],
    dependencies=[
        Depends(require_permission(PERM_RESEARCH_SUMMARY_READ_PUBLISHED)),
        Depends(require_any_role(ROLE_CANDIDATE, ROLE_ADMIN, ROLE_RESEARCHER, ROLE_AUDITOR)),
    ],
)
def get_published_summaries(
    scope: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    auth: AuthContext = Depends(require_permission(PERM_RESEARCH_SUMMARY_READ_PUBLISHED)),
    db: Session = Depends(get_db),
) -> list[PublishedResearchSummaryOut]:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise AppError(422, "INVALID_PERIOD", "date_from must not be after date_to.")
    return list_published_summaries(
        db,
        authorized_constituency_ids=get_authorized_constituency_ids(auth),
        is_admin=ROLE_ADMIN in auth.roles,
        scope_q=scope,
        date_from=date_from,
        date_to=date_to,
    )


@router.get(
    "/published/{summary_id}",
    response_model=PublishedResearchSummaryOut,
    dependencies=[
        Depends(require_permission(PERM_RESEARCH_SUMMARY_READ_PUBLISHED)),
        Depends(require_any_role(ROLE_CANDIDATE, ROLE_ADMIN, ROLE_RESEARCHER, ROLE_AUDITOR)),
    ],
)
def get_published_summary_detail(
    summary_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_RESEARCH_SUMMARY_READ_PUBLISHED)),
    db: Session = Depends(get_db),
) -> PublishedResearchSummaryOut:
    row = db.get(ResearchSummary, summary_id)
    if row is None or row.status != "published":
        raise AppError(404, "SUMMARY_NOT_FOUND", "Published research summary not found.")
    if (
        ROLE_ADMIN not in auth.roles
        and row.constituency_id is not None
        and row.constituency_id not in get_authorized_constituency_ids(auth)
    ):
        raise AppError(403, "SCOPE_DENIED", "Summary is outside your authorised scope.")
    return PublishedResearchSummaryOut.model_validate(row)


@router.get(
    "",
    response_model=list[ResearchSummaryOut],
    dependencies=[
        Depends(require_permission(PERM_RESEARCH_SUMMARY_MANAGE)),
        Depends(require_any_role(ROLE_RESEARCHER, ROLE_ADMIN)),
    ],
)
def list_drafts_and_summaries(
    status: str | None = Query(default=None),
    auth: AuthContext = Depends(require_permission(PERM_RESEARCH_SUMMARY_MANAGE)),
    db: Session = Depends(get_db),
) -> list[ResearchSummaryOut]:
    return list_authoring_summaries(
        db,
        actor_id=auth.user.id,
        is_admin=ROLE_ADMIN in auth.roles,
        status_filter=status,
    )


@router.post(
    "",
    response_model=ResearchSummaryOut,
    status_code=201,
    dependencies=[
        Depends(require_permission(PERM_RESEARCH_SUMMARY_MANAGE)),
        Depends(require_any_role(ROLE_RESEARCHER, ROLE_ADMIN)),
    ],
)
def create_summary(
    payload: ResearchSummaryCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_RESEARCH_SUMMARY_MANAGE)),
    db: Session = Depends(get_db),
) -> ResearchSummaryOut:
    return create_summary_draft(
        db,
        payload=payload,
        author_id=auth.user.id,
        authorized_constituency_ids=get_authorized_constituency_ids(auth),
        is_admin=ROLE_ADMIN in auth.roles,
        request_id=get_request_id(request),
    )


@router.patch(
    "/{summary_id}",
    response_model=ResearchSummaryOut,
    dependencies=[
        Depends(require_permission(PERM_RESEARCH_SUMMARY_MANAGE)),
        Depends(require_any_role(ROLE_RESEARCHER, ROLE_ADMIN)),
    ],
)
def edit_summary(
    summary_id: UUID,
    payload: ResearchSummaryUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_RESEARCH_SUMMARY_MANAGE)),
    db: Session = Depends(get_db),
) -> ResearchSummaryOut:
    return update_summary_draft(
        db,
        summary_id=summary_id,
        payload=payload,
        actor_id=auth.user.id,
        is_admin=ROLE_ADMIN in auth.roles,
        request_id=get_request_id(request),
    )


@router.post(
    "/{summary_id}/submit",
    response_model=ResearchSummaryOut,
    dependencies=[
        Depends(require_permission(PERM_RESEARCH_SUMMARY_MANAGE)),
        Depends(require_any_role(ROLE_RESEARCHER, ROLE_ADMIN)),
    ],
)
def submit_summary(
    summary_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_RESEARCH_SUMMARY_MANAGE)),
    db: Session = Depends(get_db),
) -> ResearchSummaryOut:
    return submit_summary_for_review(
        db,
        summary_id=summary_id,
        actor_id=auth.user.id,
        is_admin=ROLE_ADMIN in auth.roles,
        request_id=get_request_id(request),
    )


@router.post(
    "/{summary_id}/review",
    response_model=ResearchSummaryOut,
    dependencies=[
        Depends(require_permission(PERM_RESEARCH_SUMMARY_PUBLISH)),
        Depends(require_any_role(ROLE_ADMIN)),
    ],
)
def review_summary(
    summary_id: UUID,
    payload: ResearchSummaryReviewRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_RESEARCH_SUMMARY_PUBLISH)),
    db: Session = Depends(get_db),
) -> ResearchSummaryOut:
    return review_and_publish_summary(
        db,
        summary_id=summary_id,
        reviewer_id=auth.user.id,
        decision=payload.decision,
        review_notes=payload.review_notes,
        request_id=get_request_id(request),
    )
