from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.database import get_db
from mapu_api.core.errors import AppError, get_request_id
from mapu_api.modules.access_control.dependencies import (
    assert_booth_in_scope,
    get_authorized_booth_ids,
    require_any_role,
    require_permission,
)
from mapu_api.modules.access_control.policy import (
    PERM_ASSIGNMENTS_MANAGE,
    PERM_ASSIGNMENTS_READ_OWN,
    PERM_REFERENCES_MANAGE,
    PERM_REFERENCES_READ,
    PERM_VISITS_WRITE_OWN,
    ROLE_ADMIN,
    ROLE_COORDINATOR,
    ROLE_FIELD_WORKER,
    ROLE_RESEARCHER,
)
from mapu_api.modules.assignments.models import Assignment, HouseholdReference
from mapu_api.modules.assignments.phases_schemas import (
    SurveyPhaseActionRequest,
    SurveyPhaseBoothsAddRequest,
    SurveyPhaseCreateRequest,
    SurveyPhaseDetailOut,
    SurveyPhaseScheduleUpdateRequest,
    SurveyPhaseSummaryOut,
    SurveyPhaseSurveyorsAddRequest,
)
from mapu_api.modules.assignments.phases_service import (
    add_phase_booths,
    add_phase_surveyors,
    complete_phase_booth,
    create_phase,
    get_phase_detail,
    get_surveyor_phase_detail,
    list_phases,
    list_surveyor_active_phases,
    remove_phase_booth,
    remove_phase_surveyor,
    transition_phase_status,
    update_phase_schedule,
)
from mapu_api.modules.assignments.planner_schemas import (
    DailyAssignmentCreateRequest,
    DailyAssignmentOut,
    DailyAssignmentUpdateRequest,
    DailyPlannerViewOut,
)
from mapu_api.modules.assignments.planner_service import (
    accept_surveyor_daily_assignment,
    cancel_daily_assignment,
    create_daily_assignment,
    get_daily_planner_view,
    list_surveyor_daily_assignments,
    start_surveyor_daily_assignment,
    update_daily_assignment,
)
from mapu_api.modules.assignments.schemas import (
    AssignmentCreateRequest,
    AssignmentOut,
    AssignmentReassignRequest,
    BoothElectorListOut,
    ElectorAvailabilityUpdateRequest,
    HouseholdReferenceOut,
    ReferenceBatchCreateRequest,
    ReferenceUpdateRequest,
    StartInterviewRequest,
    SurveyorBoothSummaryOut,
    SurveyorDashboardOut,
)
from mapu_api.modules.assignments.service import (
    create_assignment,
    create_household_references,
    enrich_assignments,
    get_surveyor_dashboard,
    list_booth_electors,
    list_surveyor_booths,
    reassign_work,
    start_anonymous_booth_interview,
    update_elector_availability,
)
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.identity.dependencies import AuthContext, get_current_auth
from mapu_api.modules.organisation.models import Booth, User, UserGeographicScope, UserRole
from mapu_api.modules.surveys.family_schemas import (
    ElectorSearchItemOut,
    FamilyInterviewStartRequest,
    FamilyMapOut,
    FamilySurveyDetailOut,
    HouseholdSuggestionOut,
    RelationshipVerificationOut,
    RelationshipVerifyRequest,
)
from mapu_api.modules.surveys.family_service import (
    get_elector_for_family,
    get_household_suggestions,
    search_electors_for_family,
    start_family_interview,
)
from mapu_api.modules.surveys.relationship_service import (
    discover_family_relationships,
    revoke_family_relationship,
    verify_family_relationship,
)

router = APIRouter(tags=["References & Assignments"])

# Individual voter identities are limited to these approved operational roles.
_ELECTOR_ROSTER_ROLES = (
    ROLE_ADMIN,
    ROLE_RESEARCHER,
    ROLE_COORDINATOR,
    ROLE_FIELD_WORKER,
)


@router.get("/references", response_model=list[HouseholdReferenceOut])
def list_references(
    booth_id: UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_REFERENCES_READ)),
    db: Session = Depends(get_db),
) -> list[HouseholdReferenceOut]:
    stmt = select(HouseholdReference).order_by(HouseholdReference.created_at.desc())
    if ROLE_ADMIN not in auth.roles:
        allowed_booths = get_authorized_booth_ids(db, auth)
        if not allowed_booths:
            return []
        stmt = stmt.where(HouseholdReference.booth_id.in_(allowed_booths))
    if booth_id is not None:
        if ROLE_ADMIN not in auth.roles:
            assert_booth_in_scope(db, auth, booth_id)
        stmt = stmt.where(HouseholdReference.booth_id == booth_id)
    if status:
        stmt = stmt.where(HouseholdReference.status == status)
    rows = list(db.scalars(stmt.offset(offset).limit(limit)))
    return [HouseholdReferenceOut.model_validate(r) for r in rows]


@router.post("/references", response_model=list[HouseholdReferenceOut], status_code=201)
def generate_references(
    payload: ReferenceBatchCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_REFERENCES_MANAGE)),
    db: Session = Depends(get_db),
) -> list[HouseholdReferenceOut]:
    if ROLE_ADMIN not in auth.roles:
        assert_booth_in_scope(db, auth, payload.booth_id)
    created = create_household_references(
        db,
        actor_user_id=auth.user.id,
        booth_id=payload.booth_id,
        count=payload.count,
        is_synthetic=payload.is_synthetic,
        request_id=get_request_id(request),
    )
    return [HouseholdReferenceOut.model_validate(r) for r in created]


@router.patch("/references/{ref_id}", response_model=HouseholdReferenceOut)
def update_reference(
    ref_id: UUID,
    payload: ReferenceUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_REFERENCES_MANAGE)),
    db: Session = Depends(get_db),
) -> HouseholdReferenceOut:
    ref = db.get(HouseholdReference, ref_id)
    if ref is None:
        raise AppError(404, "REFERENCE_NOT_FOUND", "Household reference not found.")
    if ROLE_ADMIN not in auth.roles:
        assert_booth_in_scope(db, auth, ref.booth_id)
    if ref.status not in ("available", "inactive"):
        raise AppError(
            409,
            "REFERENCE_STATE_LOCKED",
            f"Cannot change reference in '{ref.status}' state.",
        )
    ref.status = payload.status
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="reference.updated",
        target_type="household_reference",
        target_id=ref.id,
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()
    db.refresh(ref)
    return HouseholdReferenceOut.model_validate(ref)


@router.get("/assignments", response_model=list[AssignmentOut])
def list_scoped_assignments(
    booth_id: UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> list[AssignmentOut]:
    stmt = select(Assignment).order_by(Assignment.created_at.desc())
    if ROLE_ADMIN not in auth.roles:
        allowed_booths = get_authorized_booth_ids(db, auth)
        if not allowed_booths:
            return []
        stmt = stmt.where(Assignment.booth_id.in_(allowed_booths))
    if booth_id is not None:
        if ROLE_ADMIN not in auth.roles:
            assert_booth_in_scope(db, auth, booth_id)
        stmt = stmt.where(Assignment.booth_id == booth_id)
    if status:
        stmt = stmt.where(Assignment.status == status)
    rows = list(db.scalars(stmt.offset(offset).limit(limit)))
    return [AssignmentOut(**item) for item in enrich_assignments(db, rows)]


@router.get("/me/assignments", response_model=list[AssignmentOut])
def list_my_assignments(
    booth_id: UUID | None = Query(default=None),
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_READ_OWN)),
    db: Session = Depends(get_db),
) -> list[AssignmentOut]:
    allowed_booths = get_authorized_booth_ids(db, auth)
    if not allowed_booths:
        return []
    stmt = (
        select(Assignment)
        .where(
            Assignment.field_worker_id == auth.user.id,
            Assignment.booth_id.in_(allowed_booths),
            Assignment.status != "reassigned",
        )
        .order_by(Assignment.created_at.desc())
    )
    if booth_id is not None:
        if booth_id not in allowed_booths:
            return []
        stmt = stmt.where(Assignment.booth_id == booth_id)
    rows = list(db.scalars(stmt))
    return [AssignmentOut(**item) for item in enrich_assignments(db, rows)]


@router.get("/me/booths", response_model=list[SurveyorBoothSummaryOut])
def get_my_booths(
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_READ_OWN)),
    db: Session = Depends(get_db),
) -> list[SurveyorBoothSummaryOut]:
    allowed_booths = get_authorized_booth_ids(db, auth)
    items = list_surveyor_booths(
        db,
        field_worker_id=auth.user.id,
        authorized_booths=allowed_booths,
    )
    return [SurveyorBoothSummaryOut(**item) for item in items]


@router.get("/me/dashboard", response_model=SurveyorDashboardOut)
def get_my_dashboard(
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_READ_OWN)),
    db: Session = Depends(get_db),
) -> SurveyorDashboardOut:
    allowed_booths = get_authorized_booth_ids(db, auth)
    data = get_surveyor_dashboard(
        db,
        field_worker_id=auth.user.id,
        authorized_booths=allowed_booths,
    )
    return SurveyorDashboardOut(**data)


@router.post("/me/interviews", response_model=AssignmentOut, status_code=201)
def start_my_booth_interview(
    payload: StartInterviewRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    allowed_booths = get_authorized_booth_ids(db, auth)
    item = start_anonymous_booth_interview(
        db,
        field_worker_id=auth.user.id,
        authorized_booths=allowed_booths,
        booth_id=payload.booth_id,
        elector_id=payload.elector_id,
        is_synthetic=payload.is_synthetic,
        request_id=get_request_id(request),
    )
    return AssignmentOut(**item)


@router.get("/me/electors/search", response_model=list[ElectorSearchItemOut])
def search_my_electors(
    response: Response,
    q: str = Query(default="", max_length=120),
    booth_id: UUID | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=20),
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> list[ElectorSearchItemOut]:
    allowed_booths = get_authorized_booth_ids(db, auth)
    response.headers["X-Authorized-Booths-Count"] = str(len(allowed_booths))
    return search_electors_for_family(
        db,
        authorized_booths=allowed_booths,
        q=q,
        booth_id=booth_id,
        limit=limit,
    )


@router.get("/me/electors/{elector_id}", response_model=ElectorSearchItemOut)
def get_my_elector(
    elector_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> ElectorSearchItemOut:
    allowed_booths = get_authorized_booth_ids(db, auth)
    return get_elector_for_family(
        db,
        authorized_booths=allowed_booths,
        elector_id=elector_id,
    )


@router.get(
    "/me/electors/{elector_id}/household-suggestions",
    response_model=list[HouseholdSuggestionOut],
)
def get_my_elector_household_suggestions(
    elector_id: UUID,
    limit: int = Query(default=10, ge=1, le=20),
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> list[HouseholdSuggestionOut]:
    allowed_booths = get_authorized_booth_ids(db, auth)
    return get_household_suggestions(
        db,
        authorized_booths=allowed_booths,
        elector_id=elector_id,
        limit=limit,
    )


@router.get(
    "/me/electors/{elector_id}/family-map",
    response_model=FamilyMapOut,
)
def get_my_elector_family_map(
    elector_id: UUID,
    limit_per_group: int | None = Query(default=None, ge=1, le=200),
    max_depth: int = Query(default=3, ge=1, le=4),
    max_nodes: int = Query(default=200, ge=20, le=500),
    include_dismissed: bool = Query(default=False),
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> FamilyMapOut:
    allowed_booths = get_authorized_booth_ids(db, auth)
    return discover_family_relationships(
        db,
        authorized_booths=allowed_booths,
        primary_elector_id=elector_id,
        limit_per_group=limit_per_group,
        include_dismissed=include_dismissed,
        max_depth=max_depth,
        max_nodes=max_nodes,
    )


@router.post(
    "/me/electors/{elector_id}/relationships/verify",
    response_model=RelationshipVerificationOut,
)
def verify_my_elector_relationship(
    elector_id: UUID,
    payload: RelationshipVerifyRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> RelationshipVerificationOut:
    allowed_booths = get_authorized_booth_ids(db, auth)
    return verify_family_relationship(
        db,
        actor_user_id=auth.user.id,
        authorized_booths=allowed_booths,
        person_a_elector_id=elector_id,
        person_b_elector_id=payload.candidate_elector_id,
        action=payload.action,
        proposed_relationship=payload.proposed_relationship,
        confirmed_relationship=payload.confirmed_relationship,
        evidence_category=payload.evidence_category,
        evidence_source=payload.evidence_source,
        audit_notes=payload.audit_notes,
        request_id=get_request_id(request),
    )


@router.post(
    "/me/relationships/{verification_id}/revoke",
    response_model=RelationshipVerificationOut,
)
def revoke_my_elector_relationship(
    verification_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> RelationshipVerificationOut:
    allowed_booths = get_authorized_booth_ids(db, auth)
    return revoke_family_relationship(
        db,
        actor_user_id=auth.user.id,
        authorized_booths=allowed_booths,
        verification_id=verification_id,
        request_id=get_request_id(request),
    )


@router.get("/booths/{booth_id}/electors/search", response_model=list[ElectorSearchItemOut])
def search_booth_electors(
    booth_id: UUID,
    q: str = Query(default="", max_length=120),
    limit: int = Query(default=20, ge=1, le=20),
    auth: AuthContext = Depends(require_any_role(*_ELECTOR_ROSTER_ROLES)),
    db: Session = Depends(get_db),
) -> list[ElectorSearchItemOut]:
    allowed_booths = get_authorized_booth_ids(db, auth)
    if ROLE_ADMIN not in auth.roles:
        assert_booth_in_scope(db, auth, booth_id)
    else:
        allowed_booths = {booth_id}
    return search_electors_for_family(
        db,
        authorized_booths=allowed_booths,
        q=q,
        booth_id=booth_id,
        limit=limit,
    )


@router.post("/me/family-interviews", response_model=FamilySurveyDetailOut, status_code=201)
def start_my_family_interview(
    payload: FamilyInterviewStartRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> FamilySurveyDetailOut:
    allowed_booths = get_authorized_booth_ids(db, auth)
    return start_family_interview(
        db,
        field_worker_id=auth.user.id,
        authorized_booths=allowed_booths,
        primary_elector_id=payload.primary_elector_id,
        booth_id=payload.booth_id,
        survey_version_id=payload.survey_version_id,
        consent_granted=payload.consent_granted,
        request_id=get_request_id(request),
    )


@router.get("/booths/{booth_id}/electors", response_model=BoothElectorListOut)
def get_booth_electors(
    booth_id: UUID,
    q: str | None = Query(default=None, max_length=120),
    status: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_any_role(*_ELECTOR_ROSTER_ROLES)),
    db: Session = Depends(get_db),
) -> BoothElectorListOut:
    if ROLE_ADMIN not in auth.roles:
        assert_booth_in_scope(db, auth, booth_id)
    data = list_booth_electors(
        db,
        booth_id=booth_id,
        search=q,
        status_filter=status,
        limit=limit,
        offset=offset,
    )
    return BoothElectorListOut(**data)


@router.patch("/booths/{booth_id}/electors/{elector_id}/availability")
def patch_booth_elector_availability(
    booth_id: UUID,
    elector_id: UUID,
    payload: ElectorAvailabilityUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict:
    if ROLE_ADMIN not in auth.roles:
        if ROLE_FIELD_WORKER not in auth.roles and "COORDINATOR" not in auth.roles:
            raise AppError(403, "FORBIDDEN", "Not authorised to update elector availability.")
        assert_booth_in_scope(db, auth, booth_id)
    return update_elector_availability(
        db,
        actor_user_id=auth.user.id,
        booth_id=booth_id,
        elector_id=elector_id,
        availability_status=payload.availability_status,
        request_id=get_request_id(request),
    )


@router.post("/assignments", response_model=AssignmentOut, status_code=201)
def assign_reference(
    payload: AssignmentCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    ref = db.get(HouseholdReference, payload.household_reference_id)
    if ref is None:
        raise AppError(404, "REFERENCE_NOT_FOUND", "Household reference not found.")
    if ROLE_ADMIN not in auth.roles:
        assert_booth_in_scope(db, auth, ref.booth_id)
    assignment = create_assignment(
        db,
        actor_user_id=auth.user.id,
        household_reference_id=payload.household_reference_id,
        field_worker_id=payload.field_worker_id,
        request_id=get_request_id(request),
    )
    return AssignmentOut(**enrich_assignments(db, [assignment])[0])


@router.post("/assignments/{assignment_id}/reassign", response_model=AssignmentOut)
def reassign_assignment(
    assignment_id: UUID,
    payload: AssignmentReassignRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    existing = db.get(Assignment, assignment_id)
    if existing is None:
        raise AppError(404, "ASSIGNMENT_NOT_FOUND", "Assignment not found.")
    if ROLE_ADMIN not in auth.roles:
        assert_booth_in_scope(db, auth, existing.booth_id)
    new_assignment = reassign_work(
        db,
        actor_user_id=auth.user.id,
        assignment_id=assignment_id,
        new_field_worker_id=payload.new_field_worker_id,
        request_id=get_request_id(request),
    )
    return AssignmentOut(**enrich_assignments(db, [new_assignment])[0])


@router.get("/assignments/field-workers")
def list_scoped_field_workers(
    booth_id: UUID | None = Query(default=None),
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> list[dict[str, str]]:
    if ROLE_ADMIN not in auth.roles:
        allowed_booths = get_authorized_booth_ids(db, auth)
        if not allowed_booths:
            return []
        if booth_id is not None:
            assert_booth_in_scope(db, auth, booth_id)
            target_booths = {booth_id}
        else:
            target_booths = allowed_booths
    else:
        if booth_id is not None:
            target_booths = {booth_id}
        else:
            target_booths = set(db.scalars(select(Booth.id)))

    if not target_booths:
        return []

    constituency_ids = set(
        db.scalars(select(Booth.constituency_id).where(Booth.id.in_(target_booths)))
    )
    worker_ids = set(
        db.scalars(
            select(User.id)
            .join(UserRole, UserRole.user_id == User.id)
            .join(UserGeographicScope, UserGeographicScope.user_id == User.id)
            .where(
                User.status == "active",
                UserRole.role_code == ROLE_FIELD_WORKER,
                UserRole.revoked_at.is_(None),
                (UserGeographicScope.booth_id.in_(target_booths))
                | (
                    UserGeographicScope.booth_id.is_(None)
                    & UserGeographicScope.constituency_id.in_(constituency_ids)
                ),
            )
        )
    )
    if not worker_ids:
        return []
    workers = list(
        db.scalars(select(User).where(User.id.in_(worker_ids)).order_by(User.display_name))
    )
    return [
        {
            "id": str(w.id),
            "display_name": w.display_name,
            "email": w.email or w.username or w.display_name,
        }
        for w in workers
    ]


@router.get("/assignments/daily", response_model=DailyPlannerViewOut)
def get_daily_planner(
    assignment_date: date | None = Query(default=None),
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> DailyPlannerViewOut:
    allowed_booths = get_authorized_booth_ids(db, auth)
    return get_daily_planner_view(
        db,
        target_date=assignment_date,
        authorized_booth_ids=allowed_booths,
        is_admin=ROLE_ADMIN in auth.roles,
    )


@router.post("/assignments/daily", response_model=DailyAssignmentOut, status_code=201)
def create_daily_planner_assignment(
    payload: DailyAssignmentCreateRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> DailyAssignmentOut:
    if ROLE_ADMIN not in auth.roles:
        assert_booth_in_scope(db, auth, payload.booth_id)
    return create_daily_assignment(
        db,
        payload=payload,
        actor_user_id=auth.user.id,
        idempotency_key=idempotency_key,
        request_id=get_request_id(request),
    )


@router.patch("/assignments/daily/{daily_id}", response_model=DailyAssignmentOut)
def edit_daily_planner_assignment(
    daily_id: UUID,
    payload: DailyAssignmentUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> DailyAssignmentOut:
    return update_daily_assignment(
        db,
        daily_id=daily_id,
        payload=payload,
        actor_user_id=auth.user.id,
        request_id=get_request_id(request),
    )


@router.post("/assignments/daily/{daily_id}/cancel", response_model=DailyAssignmentOut)
def cancel_daily_planner_assignment(
    daily_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> DailyAssignmentOut:
    return cancel_daily_assignment(
        db,
        daily_id=daily_id,
        actor_user_id=auth.user.id,
        request_id=get_request_id(request),
    )


@router.get("/me/daily-assignments", response_model=list[DailyAssignmentOut])
def my_daily_assignments(
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_READ_OWN)),
    db: Session = Depends(get_db),
) -> list[DailyAssignmentOut]:
    if ROLE_FIELD_WORKER not in auth.roles:
        raise AppError(403, "FORBIDDEN", "Only field surveyors can view their daily assignments.")
    return list_surveyor_daily_assignments(db, field_worker_id=auth.user.id)


@router.post("/me/daily-assignments/{daily_id}/accept", response_model=DailyAssignmentOut)
def accept_my_daily_assignment(
    daily_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_READ_OWN)),
    db: Session = Depends(get_db),
) -> DailyAssignmentOut:
    if ROLE_FIELD_WORKER not in auth.roles:
        raise AppError(403, "FORBIDDEN", "Only field surveyors can accept daily assignments.")
    return accept_surveyor_daily_assignment(
        db,
        daily_id=daily_id,
        field_worker_id=auth.user.id,
        request_id=get_request_id(request),
    )


@router.post("/me/daily-assignments/{daily_id}/start", response_model=AssignmentOut)
def start_my_daily_assignment(
    daily_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_VISITS_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    if ROLE_FIELD_WORKER not in auth.roles:
        raise AppError(403, "FORBIDDEN", "Only field surveyors can start field interviews.")
    authorized_booths = get_authorized_booth_ids(db, auth)
    asg = start_surveyor_daily_assignment(
        db,
        daily_id=daily_id,
        field_worker_id=auth.user.id,
        authorized_booths=authorized_booths,
        request_id=get_request_id(request),
    )
    return AssignmentOut(**asg)


# --- Phase-Based Fieldwork Management ---


@router.post("/phases", response_model=SurveyPhaseDetailOut, status_code=201)
def create_survey_phase(
    payload: SurveyPhaseCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return create_phase(
        db,
        actor_user_id=auth.user.id,
        payload=payload,
        request_id=get_request_id(request),
    )


@router.get("/phases", response_model=list[SurveyPhaseSummaryOut])
def get_survey_phases(
    constituency_id: UUID | None = Query(default=None),
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> list[SurveyPhaseSummaryOut]:
    return list_phases(db, constituency_id=constituency_id)


@router.get("/phases/{phase_id}", response_model=SurveyPhaseDetailOut)
def get_survey_phase(
    phase_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return get_phase_detail(db, phase_id=phase_id)


@router.post("/phases/{phase_id}/activate", response_model=SurveyPhaseDetailOut)
def activate_survey_phase(
    phase_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return transition_phase_status(
        db,
        actor_user_id=auth.user.id,
        phase_id=phase_id,
        target_status="active",
        request_id=get_request_id(request),
    )


@router.post("/phases/{phase_id}/pause", response_model=SurveyPhaseDetailOut)
def pause_survey_phase(
    phase_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return transition_phase_status(
        db,
        actor_user_id=auth.user.id,
        phase_id=phase_id,
        target_status="paused",
        request_id=get_request_id(request),
    )


@router.post("/phases/{phase_id}/resume", response_model=SurveyPhaseDetailOut)
def resume_survey_phase(
    phase_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return transition_phase_status(
        db,
        actor_user_id=auth.user.id,
        phase_id=phase_id,
        target_status="active",
        request_id=get_request_id(request),
    )


@router.post("/phases/{phase_id}/complete", response_model=SurveyPhaseDetailOut)
def complete_survey_phase(
    phase_id: UUID,
    request: Request,
    payload: SurveyPhaseActionRequest = SurveyPhaseActionRequest(),
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return transition_phase_status(
        db,
        actor_user_id=auth.user.id,
        phase_id=phase_id,
        target_status="completed",
        reason=payload.reason,
        request_id=get_request_id(request),
    )


@router.post("/phases/{phase_id}/cancel", response_model=SurveyPhaseDetailOut)
def cancel_survey_phase(
    phase_id: UUID,
    request: Request,
    payload: SurveyPhaseActionRequest = SurveyPhaseActionRequest(),
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return transition_phase_status(
        db,
        actor_user_id=auth.user.id,
        phase_id=phase_id,
        target_status="cancelled",
        reason=payload.reason,
        request_id=get_request_id(request),
    )


@router.patch("/phases/{phase_id}/schedule", response_model=SurveyPhaseDetailOut)
def update_survey_phase_schedule(
    phase_id: UUID,
    payload: SurveyPhaseScheduleUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return update_phase_schedule(
        db,
        actor_user_id=auth.user.id,
        phase_id=phase_id,
        planned_start_date=payload.planned_start_date,
        target_completion_date=payload.target_completion_date,
        reason=payload.reason,
        request_id=get_request_id(request),
    )


@router.post("/phases/{phase_id}/booths", response_model=SurveyPhaseDetailOut)
def add_survey_phase_booths(
    phase_id: UUID,
    payload: SurveyPhaseBoothsAddRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return add_phase_booths(
        db,
        actor_user_id=auth.user.id,
        phase_id=phase_id,
        booth_ids=payload.booth_ids,
        request_id=get_request_id(request),
    )


@router.delete("/phases/{phase_id}/booths/{booth_id}", response_model=SurveyPhaseDetailOut)
def remove_survey_phase_booth(
    phase_id: UUID,
    booth_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return remove_phase_booth(
        db,
        actor_user_id=auth.user.id,
        phase_id=phase_id,
        booth_id=booth_id,
        request_id=get_request_id(request),
    )


@router.post("/phases/{phase_id}/booths/{booth_id}/complete", response_model=SurveyPhaseDetailOut)
def finalize_survey_phase_booth(
    phase_id: UUID,
    booth_id: UUID,
    request: Request,
    payload: SurveyPhaseActionRequest = SurveyPhaseActionRequest(),
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return complete_phase_booth(
        db,
        actor_user_id=auth.user.id,
        phase_id=phase_id,
        booth_id=booth_id,
        reason=payload.reason,
        request_id=get_request_id(request),
    )


@router.post("/phases/{phase_id}/surveyors", response_model=SurveyPhaseDetailOut)
def add_survey_phase_surveyors(
    phase_id: UUID,
    payload: SurveyPhaseSurveyorsAddRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return add_phase_surveyors(
        db,
        actor_user_id=auth.user.id,
        phase_id=phase_id,
        field_worker_ids=payload.field_worker_ids,
        request_id=get_request_id(request),
    )


@router.delete(
    "/phases/{phase_id}/surveyors/{field_worker_id}", response_model=SurveyPhaseDetailOut
)
def remove_survey_phase_surveyor(
    phase_id: UUID,
    field_worker_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_MANAGE)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return remove_phase_surveyor(
        db,
        actor_user_id=auth.user.id,
        phase_id=phase_id,
        field_worker_id=field_worker_id,
        request_id=get_request_id(request),
    )


@router.get("/me/phases", response_model=list[SurveyPhaseDetailOut])
def get_my_active_phases(
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_READ_OWN)),
    db: Session = Depends(get_db),
) -> list[SurveyPhaseDetailOut]:
    return list_surveyor_active_phases(db, field_worker_id=auth.user.id)


@router.get("/me/phases/{phase_id}", response_model=SurveyPhaseDetailOut)
def get_my_active_phase(
    phase_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_ASSIGNMENTS_READ_OWN)),
    db: Session = Depends(get_db),
) -> SurveyPhaseDetailOut:
    return get_surveyor_phase_detail(db, field_worker_id=auth.user.id, phase_id=phase_id)
