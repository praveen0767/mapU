import csv
import io
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, Query, Request, UploadFile
from fastapi.responses import Response as FastAPIResponse
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.config import settings
from mapu_api.core.database import get_db
from mapu_api.core.errors import AppError, get_request_id
from mapu_api.modules.access_control.dependencies import (
    get_authorized_booth_ids,
    require_permission,
)
from mapu_api.modules.access_control.policy import (
    PERM_SUBMISSIONS_READ_METADATA,
    PERM_SUBMISSIONS_READ_OWN,
    PERM_VISITS_WRITE_OWN,
    ROLE_ADMIN,
    ROLE_COORDINATOR,
)
from mapu_api.modules.assignments.models import Assignment
from mapu_api.modules.assignments.service import list_booth_electors
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.identity.dependencies import AuthContext
from mapu_api.modules.questionnaires.models import Question
from mapu_api.modules.questionnaires.workflow import derive_workflow_config
from mapu_api.modules.surveys.evidence import (
    list_visit_evidence_photos,
    read_evidence_photo_bytes,
    save_visit_evidence_photo,
    verify_photo_token,
)
from mapu_api.modules.surveys.family_schemas import (
    FamilyMembersSaveRequest,
    FamilySurveyDetailOut,
    FamilySurveySummaryOut,
)
from mapu_api.modules.surveys.family_service import (
    get_family_survey_detail,
    list_my_family_surveys,
    save_family_members_and_survey,
)
from mapu_api.modules.surveys.models import VisitEvidencePhoto
from mapu_api.modules.surveys.schemas import (
    BoothOperationDetailOut,
    BoothOperationsRegistryOut,
    InterviewOperationDetailOut,
    OperationsSubmissionDetailOut,
    OperationsSubmissionListOut,
    OperationsSummaryOut,
    SubmissionSummaryOut,
    VisitDetailOut,
    VisitDraftSaveRequest,
    VisitEvidencePhotoOut,
    VisitStartRequest,
    VisitSubmitReceiptOut,
    VisitSubmitRequest,
)
from mapu_api.modules.surveys.service import (
    _load_visit_with_responses,
    _to_visit_detail,
    delete_visit_draft,
    get_booth_operation_detail,
    get_interview_operation_detail,
    get_operations_submission_detail,
    get_operations_summary,
    list_booth_operations,
    list_operations_submissions,
    list_submissions_metadata,
    save_visit_draft,
    start_or_resume_visit,
    submit_visit,
)

router = APIRouter(tags=["Visits & Submissions"])


@router.post("/visits/start", response_model=VisitDetailOut)
def start_visit(
    payload: VisitStartRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> VisitDetailOut:
    authorized_booths = get_authorized_booth_ids(db, auth)
    return start_or_resume_visit(
        db,
        field_worker_id=auth.user.id,
        authorized_booths=authorized_booths,
        assignment_id=payload.assignment_id,
        visit_number=payload.visit_number,
        survey_version_id=payload.survey_version_id,
        request_id=get_request_id(request),
    )


@router.get("/visits/{visit_id}", response_model=VisitDetailOut)
def get_visit(
    visit_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> VisitDetailOut:
    authorized_booths = get_authorized_booth_ids(db, auth)
    visit = _load_visit_with_responses(db, visit_id)
    assignment = db.get(Assignment, visit.assignment_id)
    if (
        visit.field_worker_id != auth.user.id
        or assignment is None
        or assignment.booth_id not in authorized_booths
    ):
        raise AppError(404, "VISIT_NOT_FOUND", "Visit not found.")
    return _to_visit_detail(db, visit, include_answers=(visit.status == "draft"))


@router.get("/me/family-surveys", response_model=list[FamilySurveySummaryOut])
def get_my_family_surveys(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> list[FamilySurveySummaryOut]:
    authorized_booths = get_authorized_booth_ids(db, auth)
    return list_my_family_surveys(
        db,
        field_worker_id=auth.user.id,
        authorized_booths=authorized_booths,
        status_filter=status,
        limit=limit,
    )


@router.get("/visits/{visit_id}/family-members", response_model=FamilySurveyDetailOut)
def get_visit_family_members(
    visit_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> FamilySurveyDetailOut:
    authorized_booths = get_authorized_booth_ids(db, auth)
    return get_family_survey_detail(
        db,
        visit_id=visit_id,
        field_worker_id=auth.user.id,
        authorized_booths=authorized_booths,
    )


@router.put("/visits/{visit_id}/family-members", response_model=FamilySurveyDetailOut)
def save_visit_family_members(
    visit_id: UUID,
    payload: FamilyMembersSaveRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> FamilySurveyDetailOut:
    authorized_booths = get_authorized_booth_ids(db, auth)
    return save_family_members_and_survey(
        db,
        visit_id=visit_id,
        field_worker_id=auth.user.id,
        authorized_booths=authorized_booths,
        payload=payload,
        idempotency_key=idempotency_key,
        request_id=get_request_id(request),
    )


@router.put("/visits/{visit_id}/draft", response_model=VisitDetailOut)
def save_draft(
    visit_id: UUID,
    payload: VisitDraftSaveRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> VisitDetailOut:
    authorized_booths = get_authorized_booth_ids(db, auth)
    return save_visit_draft(
        db,
        visit_id=visit_id,
        field_worker_id=auth.user.id,
        authorized_booths=authorized_booths,
        version_lock=payload.version_lock,
        answers=payload.answers,
        respondent_name=payload.respondent_name,
        respondent_name_consent=payload.respondent_name_consent,
        request_id=get_request_id(request),
    )


@router.delete("/visits/{visit_id}/draft", status_code=204)
def remove_draft(
    visit_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> None:
    authorized_booths = get_authorized_booth_ids(db, auth)
    delete_visit_draft(
        db,
        visit_id=visit_id,
        field_worker_id=auth.user.id,
        authorized_booths=authorized_booths,
        request_id=get_request_id(request),
    )


@router.post("/visits/{visit_id}/submit", response_model=VisitSubmitReceiptOut)
def submit_visit_endpoint(
    visit_id: UUID,
    payload: VisitSubmitRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> VisitSubmitReceiptOut:
    authorized_booths = get_authorized_booth_ids(db, auth)
    visit = submit_visit(
        db,
        visit_id=visit_id,
        field_worker_id=auth.user.id,
        authorized_booths=authorized_booths,
        version_lock=payload.version_lock,
        answers=payload.answers,
        respondent_name=payload.respondent_name,
        respondent_name_consent=payload.respondent_name_consent,
        idempotency_key=idempotency_key,
        request_id=get_request_id(request),
    )
    assert visit.submitted_at is not None
    q_rows = list(
        db.scalars(select(Question).where(Question.survey_version_id == visit.survey_version_id))
    )
    wf = derive_workflow_config(q_rows)
    assignment = db.get(Assignment, visit.assignment_id)
    return VisitSubmitReceiptOut(
        visit_id=visit.id,
        household_reference_id=visit.household_reference_id,
        visit_number=visit.visit_number,
        status=visit.status,
        survey_version_id=visit.survey_version_id,
        submitted_at=visit.submitted_at,
        workflow_mode=wf.workflow_mode,
        visit_count=wf.visit_count,
        requires_visit_2=wf.requires_visit_2,
        assignment_completed=bool(assignment and assignment.status == "completed"),
    )


@router.post("/visits/{visit_id}/evidence", response_model=VisitEvidencePhotoOut, status_code=201)
async def upload_visit_evidence(
    visit_id: UUID,
    request: Request,
    file: UploadFile = File(...),
    purpose_acknowledged: bool = Form(default=False),
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> VisitEvidencePhotoOut:
    if not settings.evidence_uploads_enabled:
        raise AppError(503, "EVIDENCE_UPLOADS_DISABLED", "Photo evidence uploads are disabled.")
    authorized_booths = get_authorized_booth_ids(db, auth)
    return await save_visit_evidence_photo(
        db,
        visit_id=visit_id,
        actor_user_id=auth.user.id,
        authorized_booths=authorized_booths,
        purpose_acknowledged=purpose_acknowledged,
        upload=file,
        request_id=get_request_id(request),
    )


@router.get("/visits/{visit_id}/evidence", response_model=list[VisitEvidencePhotoOut])
def get_visit_evidence_list(
    visit_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> list[VisitEvidencePhotoOut]:
    return list_visit_evidence_photos(
        db,
        visit_id=visit_id,
        actor_user_id=auth.user.id,
        is_admin=ROLE_ADMIN in auth.roles,
    )


@router.get("/visits/evidence/{photo_id}")
def download_visit_evidence(
    photo_id: UUID,
    expires: int = Query(...),
    sig: str = Query(...),
    db: Session = Depends(get_db),
) -> FastAPIResponse:
    if not verify_photo_token(photo_id, expires, sig):
        raise AppError(403, "INVALID_EVIDENCE_TOKEN", "Evidence access link is invalid or expired.")
    photo = db.get(VisitEvidencePhoto, photo_id)
    if photo is None:
        raise AppError(404, "EVIDENCE_NOT_FOUND", "Evidence photo not found.")
    data, mime = read_evidence_photo_bytes(db, photo_id)
    return FastAPIResponse(
        content=data,
        media_type=mime,
        headers={
            "Cache-Control": "private, max-age=300",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/me/submissions", response_model=list[SubmissionSummaryOut])
def get_my_submissions(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_SUBMISSIONS_READ_OWN)),
    db: Session = Depends(get_db),
) -> list[SubmissionSummaryOut]:
    allowed_booths = get_authorized_booth_ids(db, auth)
    rows = list_submissions_metadata(
        db,
        field_worker_id=auth.user.id,
        allowed_booths=allowed_booths,
        limit=limit,
        offset=offset,
    )
    return [SubmissionSummaryOut(**r) for r in rows]


@router.get("/submissions", response_model=list[SubmissionSummaryOut])
def list_scoped_submissions(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_SUBMISSIONS_READ_METADATA)),
    db: Session = Depends(get_db),
) -> list[SubmissionSummaryOut]:
    allowed_booths = None if ROLE_ADMIN in auth.roles else get_authorized_booth_ids(db, auth)
    rows = list_submissions_metadata(
        db,
        field_worker_id=None,
        allowed_booths=allowed_booths,
        limit=limit,
        offset=offset,
    )
    return [SubmissionSummaryOut(**r) for r in rows]


@router.get("/operations/summary", response_model=OperationsSummaryOut)
def operations_summary(
    constituency_id: UUID | None = Query(default=None),
    booth_id: UUID | None = Query(default=None),
    questionnaire_code: str | None = Query(default=None),
    survey_version_id: UUID | None = Query(default=None),
    visit_stage: int | None = Query(default=None, ge=1, le=2),
    status: str | None = Query(default=None, pattern="^(draft|submitted)$"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    auth: AuthContext = Depends(require_permission(PERM_SUBMISSIONS_READ_METADATA)),
    db: Session = Depends(get_db),
) -> OperationsSummaryOut:
    allowed_booths = None if ROLE_ADMIN in auth.roles else get_authorized_booth_ids(db, auth)
    return get_operations_summary(
        db,
        allowed_booths=allowed_booths,
        constituency_id=constituency_id,
        booth_id=booth_id,
        questionnaire_code=questionnaire_code,
        survey_version_id=survey_version_id,
        visit_stage=visit_stage,
        status=status,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/operations/submissions", response_model=OperationsSubmissionListOut)
def operations_submissions(
    constituency_id: UUID | None = Query(default=None),
    booth_id: UUID | None = Query(default=None),
    questionnaire_code: str | None = Query(default=None),
    survey_version_id: UUID | None = Query(default=None),
    visit_stage: int | None = Query(default=None, ge=1, le=2),
    status: str | None = Query(default=None, pattern="^(draft|submitted)$"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_SUBMISSIONS_READ_METADATA)),
    db: Session = Depends(get_db),
) -> OperationsSubmissionListOut:
    allowed_booths = None if ROLE_ADMIN in auth.roles else get_authorized_booth_ids(db, auth)
    return list_operations_submissions(
        db,
        allowed_booths=allowed_booths,
        constituency_id=constituency_id,
        booth_id=booth_id,
        questionnaire_code=questionnaire_code,
        survey_version_id=survey_version_id,
        visit_stage=visit_stage,
        status=status,
        date_from=date_from,
        date_to=date_to,
        search=q,
        limit=limit,
        offset=offset,
    )


@router.get("/operations/submissions/{visit_id}", response_model=OperationsSubmissionDetailOut)
def operations_submission_detail(
    visit_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_SUBMISSIONS_READ_METADATA)),
    db: Session = Depends(get_db),
) -> OperationsSubmissionDetailOut:
    allowed_booths = None if ROLE_ADMIN in auth.roles else get_authorized_booth_ids(db, auth)
    return get_operations_submission_detail(
        db,
        visit_id=visit_id,
        allowed_booths=allowed_booths,
    )


@router.get("/operations/booths", response_model=BoothOperationsRegistryOut)
def operations_booths(
    constituency_id: UUID | None = Query(default=None),
    state: str | None = Query(default=None, max_length=80),
    q: str | None = Query(default=None, max_length=120),
    completion_state: str | None = Query(default=None, max_length=40),
    assigned: str | None = Query(default=None, pattern="^(all|assigned|unassigned)$"),
    sort_by: str = Query(
        default="booth_code",
        pattern="^(booth_code|booth_name|interviews|visit_1|visit_2|completion_state|last_activity)$",
    ),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_SUBMISSIONS_READ_METADATA)),
    db: Session = Depends(get_db),
) -> BoothOperationsRegistryOut:
    allowed_booths = None if ROLE_ADMIN in auth.roles else get_authorized_booth_ids(db, auth)
    include_surveyors = bool(auth.roles & {ROLE_ADMIN, ROLE_COORDINATOR})
    return list_booth_operations(
        db,
        allowed_booths=allowed_booths,
        include_surveyor_names=include_surveyors,
        constituency_id=constituency_id,
        state_name=state,
        search=q,
        completion_state=completion_state,
        assigned_filter=assigned,
        sort_by=sort_by,
        sort_dir=sort_dir,
        limit=limit,
        offset=offset,
    )


@router.get("/operations/booths/{booth_id}", response_model=BoothOperationDetailOut)
def operations_booth_detail(
    booth_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_SUBMISSIONS_READ_METADATA)),
    db: Session = Depends(get_db),
) -> BoothOperationDetailOut:
    allowed_booths = None if ROLE_ADMIN in auth.roles else get_authorized_booth_ids(db, auth)
    include_surveyors = bool(auth.roles & {ROLE_ADMIN, ROLE_COORDINATOR})
    return get_booth_operation_detail(
        db,
        booth_id=booth_id,
        allowed_booths=allowed_booths,
        include_surveyor_names=include_surveyors,
    )


@router.get("/operations/interviews/{assignment_id}", response_model=InterviewOperationDetailOut)
def operations_interview_detail(
    assignment_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_SUBMISSIONS_READ_METADATA)),
    db: Session = Depends(get_db),
) -> InterviewOperationDetailOut:
    allowed_booths = None if ROLE_ADMIN in auth.roles else get_authorized_booth_ids(db, auth)
    return get_interview_operation_detail(
        db,
        assignment_id=assignment_id,
        allowed_booths=allowed_booths,
    )


def _safe_csv_cell(val: object) -> str:
    s = "" if val is None else str(val)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


@router.get("/operations/booths/{booth_id}/export.csv")
def export_booth_electors_csv(
    booth_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_SUBMISSIONS_READ_METADATA)),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    allowed_booths = None if ROLE_ADMIN in auth.roles else get_authorized_booth_ids(db, auth)
    if allowed_booths is not None and booth_id not in allowed_booths:
        raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found.")

    roster = list_booth_electors(db, booth_id=booth_id, limit=5000, offset=0)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Booth ID",
            "Polling Station",
            "Serial No",
            "Elector Name",
            "Elector Address",
            "Synthetic",
            "Check-In Status",
            "Interview Reference",
            "Consent Status",
            "Visit 1 Status",
            "Visit 2 Status",
            "Last Updated",
        ]
    )
    for row in roster["items"]:
        writer.writerow(
            [
                _safe_csv_cell(roster["booth_code"]),
                _safe_csv_cell(roster["booth_name"]),
                _safe_csv_cell(row["serial_number"]),
                _safe_csv_cell(row["full_name"]),
                _safe_csv_cell(row["address"]),
                "Yes" if row["is_synthetic"] else "No",
                _safe_csv_cell(row["checkin_status"]),
                _safe_csv_cell(row["reference_code"] or ""),
                _safe_csv_cell(row["consent_status"]),
                _safe_csv_cell(row["visit_1_status"]),
                _safe_csv_cell(row["visit_2_status"]),
                _safe_csv_cell(
                    row["last_updated_at"].isoformat() if row["last_updated_at"] else ""
                ),
            ]
        )

    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="operations.booth_electors_exported",
        target_type="booth",
        target_id=booth_id,
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()

    filename = f"mapu_{roster['booth_code']}_elector_checkin.csv"
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
