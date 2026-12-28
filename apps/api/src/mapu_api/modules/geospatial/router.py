from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.config import settings
from mapu_api.core.database import get_db
from mapu_api.core.errors import AppError, get_request_id
from mapu_api.modules.access_control.dependencies import (
    get_authorized_booth_ids,
    require_any_role,
    require_permission,
)
from mapu_api.modules.access_control.policy import (
    PERM_GEOGRAPHY_MANAGE,
    PERM_GEOGRAPHY_READ,
    ROLE_ADMIN,
    ROLE_AUDITOR,
    ROLE_CANDIDATE,
    ROLE_COORDINATOR,
    ROLE_RESEARCHER,
)
from mapu_api.modules.geospatial.schemas import (
    BoothCandidateCoordinateIn,
    BoothGeospatialOut,
    BoothRejectCoordinateIn,
    BoothVerifyCoordinateIn,
    BoothVoterListOut,
    ConstituencyBoothsGeospatialOut,
    ConstituencyCadreGeospatialOut,
    ConstituencyGeometryOut,
    ConstituencyLayersOut,
    ConstituencyOperationalMapOut,
    GeographicQualityOut,
)
from mapu_api.modules.geospatial.service import (
    get_booth_voters_page,
    get_constituency_booths_geospatial,
    get_constituency_cadre_geospatial,
    get_constituency_geometry,
    get_constituency_layers,
    get_constituency_operational_map,
    get_geographic_quality,
    reject_booth_coordinate,
    submit_booth_candidate_coordinate,
    verify_booth_coordinate,
)
from mapu_api.modules.identity.dependencies import AuthContext
from mapu_api.modules.organisation.models import Booth, Constituency

router = APIRouter(prefix="/geospatial", tags=["Geospatial"])

_read_deps = [
    Depends(require_permission(PERM_GEOGRAPHY_READ)),
    Depends(
        require_any_role(
            ROLE_ADMIN, ROLE_RESEARCHER, ROLE_CANDIDATE, ROLE_COORDINATOR, ROLE_AUDITOR
        )
    ),
]

# Candidate Portal includes the scoped booth voter roster; Auditor remains denied.
_voter_read_deps = [
    Depends(require_permission(PERM_GEOGRAPHY_READ)),
    Depends(require_any_role(ROLE_ADMIN, ROLE_RESEARCHER, ROLE_CANDIDATE, ROLE_COORDINATOR)),
]


_CADRE_DIRECTORY_ROLES = {ROLE_ADMIN, ROLE_RESEARCHER, ROLE_CANDIDATE}


def _is_candidate_only(auth: AuthContext) -> bool:
    return (
        ROLE_CANDIDATE in auth.roles
        and ROLE_ADMIN not in auth.roles
        and ROLE_RESEARCHER not in auth.roles
    )


def _require_cadre_geospatial_access(auth: AuthContext) -> None:
    if not (auth.roles & _CADRE_DIRECTORY_ROLES):
        raise AppError(
            403,
            "CADRE_ACCESS_DENIED",
            "Cadre locations are restricted to Administrators, Political Researchers, and Candidate accounts.",
        )


_admin_verify_deps = [
    Depends(require_permission(PERM_GEOGRAPHY_MANAGE)),
    Depends(require_any_role(ROLE_ADMIN)),
]


def _resolve_authorized_constituency(
    db: Session, auth: AuthContext, constituency_id: UUID
) -> tuple[Constituency, set[UUID]]:
    constituency = db.get(Constituency, constituency_id)
    if constituency is None:
        raise AppError(404, "CONSTITUENCY_NOT_FOUND", "Constituency not found.")
    allowed_booths = get_authorized_booth_ids(db, auth)
    if not allowed_booths:
        raise AppError(403, "SCOPE_DENIED", "No geographic scope is assigned to this account.")
    scoped_booths = set(
        db.scalars(
            select(Booth.id).where(
                Booth.constituency_id == constituency_id,
                Booth.id.in_(allowed_booths),
            )
        )
    )
    if not scoped_booths and ROLE_ADMIN not in auth.roles:
        raise AppError(403, "SCOPE_DENIED", "Constituency is outside your authorised scope.")
    if not scoped_booths and ROLE_ADMIN in auth.roles:
        # Admin viewing a newly created constituency that has no booths yet
        scoped_booths = set()
    return constituency, scoped_booths


@router.get(
    "/constituencies/{constituency_id}/geometry",
    response_model=ConstituencyGeometryOut,
    dependencies=_read_deps,
)
def constituency_geometry(
    constituency_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> ConstituencyGeometryOut:
    constituency, _ = _resolve_authorized_constituency(db, auth, constituency_id)
    return get_constituency_geometry(db, constituency)


@router.get(
    "/constituencies/{constituency_id}/booths",
    response_model=ConstituencyBoothsGeospatialOut,
    dependencies=_read_deps,
)
def constituency_booths(
    constituency_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> ConstituencyBoothsGeospatialOut:
    constituency, scoped_booths = _resolve_authorized_constituency(db, auth, constituency_id)
    return get_constituency_booths_geospatial(
        db, constituency=constituency, scoped_booth_ids=scoped_booths
    )


@router.get(
    "/constituencies/{constituency_id}/operational",
    response_model=ConstituencyOperationalMapOut,
    dependencies=_read_deps,
)
def constituency_operational(
    constituency_id: UUID,
    period_start: date | None = None,
    period_end: date | None = None,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> ConstituencyOperationalMapOut:
    if period_start is not None and period_end is not None and period_start > period_end:
        raise AppError(422, "INVALID_PERIOD", "period_start must not be after period_end.")
    constituency, scoped_booths = _resolve_authorized_constituency(db, auth, constituency_id)
    res = get_constituency_operational_map(
        db,
        constituency=constituency,
        scoped_booth_ids=scoped_booths,
        period_start=period_start,
        period_end=period_end,
    )
    if _is_candidate_only(auth):
        thresh = settings.candidate_suppression_threshold
        for b in res.booths:
            if 0 < (b.submitted_v1 + b.submitted_v2) < thresh:
                b.submitted_v1 = 0
                b.submitted_v2 = 0
                b.draft_visits = 0
                b.overall_completion_pct = None
                b.visit_1_pct = None
                b.visit_2_pct = None
        if 0 < res.submitted_v1 < thresh:
            res.submitted_v1 = 0
            res.visit_1_completion_pct = None
            res.overall_completion_pct = None
    return res


@router.get(
    "/constituencies/{constituency_id}/quality",
    response_model=GeographicQualityOut,
    dependencies=_read_deps,
)
def constituency_quality(
    constituency_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> GeographicQualityOut:
    constituency, scoped_booths = _resolve_authorized_constituency(db, auth, constituency_id)
    return get_geographic_quality(db, constituency=constituency, scoped_booth_ids=scoped_booths)


@router.get(
    "/constituencies/{constituency_id}/layers",
    response_model=ConstituencyLayersOut,
    dependencies=_read_deps,
)
def constituency_layers(
    constituency_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> ConstituencyLayersOut:
    constituency, scoped_booths = _resolve_authorized_constituency(db, auth, constituency_id)
    return get_constituency_layers(
        db,
        constituency=constituency,
        scoped_booth_ids=scoped_booths,
        include_cadre_layer=bool(auth.roles & _CADRE_DIRECTORY_ROLES),
    )


@router.get(
    "/constituencies/{constituency_id}/cadres",
    response_model=ConstituencyCadreGeospatialOut,
    dependencies=_read_deps,
)
def constituency_cadres(
    constituency_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> ConstituencyCadreGeospatialOut:
    _require_cadre_geospatial_access(auth)
    constituency, scoped_booths = _resolve_authorized_constituency(db, auth, constituency_id)
    return get_constituency_cadre_geospatial(
        db, constituency=constituency, scoped_booth_ids=scoped_booths
    )


@router.get(
    "/booths/{booth_id}/voters",
    response_model=BoothVoterListOut,
    dependencies=_voter_read_deps,
)
def booth_voters(
    booth_id: UUID,
    gender: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=40, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> BoothVoterListOut:
    booth = db.get(Booth, booth_id)
    if booth is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found.")
    allowed = get_authorized_booth_ids(db, auth)
    if booth.id not in allowed:
        raise AppError(403, "SCOPE_DENIED", "Booth is outside your authorised scope.")
    return get_booth_voters_page(db, booth=booth, gender=gender, q=q, limit=limit, offset=offset)


def _resolve_booth_for_admin(db: Session, booth_id: UUID) -> tuple[Booth, str]:
    booth = db.get(Booth, booth_id)
    if booth is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found.")
    const = db.get(Constituency, booth.constituency_id)
    if const is None:
        raise AppError(404, "CONSTITUENCY_NOT_FOUND", "Parent constituency not found.")
    return booth, const.code


@router.post(
    "/booths/{booth_id}/candidate",
    response_model=BoothGeospatialOut,
    dependencies=_admin_verify_deps,
)
def submit_booth_candidate(
    booth_id: UUID,
    payload: BoothCandidateCoordinateIn,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_MANAGE)),
    db: Session = Depends(get_db),
) -> BoothGeospatialOut:
    booth, const_code = _resolve_booth_for_admin(db, booth_id)
    return submit_booth_candidate_coordinate(
        db,
        booth=booth,
        constituency_code=const_code,
        payload=payload,
        actor_user_id=auth.user.id,
        request_id=get_request_id(request),
    )


@router.post(
    "/booths/{booth_id}/verify",
    response_model=BoothGeospatialOut,
    dependencies=_admin_verify_deps,
)
def verify_booth_location(
    booth_id: UUID,
    payload: BoothVerifyCoordinateIn,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_MANAGE)),
    db: Session = Depends(get_db),
) -> BoothGeospatialOut:
    booth, const_code = _resolve_booth_for_admin(db, booth_id)
    return verify_booth_coordinate(
        db,
        booth=booth,
        constituency_code=const_code,
        payload=payload,
        actor_user_id=auth.user.id,
        request_id=get_request_id(request),
    )


@router.post(
    "/booths/{booth_id}/reject",
    response_model=BoothGeospatialOut,
    dependencies=_admin_verify_deps,
)
def reject_booth_location(
    booth_id: UUID,
    payload: BoothRejectCoordinateIn,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_MANAGE)),
    db: Session = Depends(get_db),
) -> BoothGeospatialOut:
    booth, const_code = _resolve_booth_for_admin(db, booth_id)
    return reject_booth_coordinate(
        db,
        booth=booth,
        constituency_code=const_code,
        payload=payload,
        actor_user_id=auth.user.id,
        request_id=get_request_id(request),
    )
