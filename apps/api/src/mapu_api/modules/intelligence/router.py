from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.database import get_db
from mapu_api.core.errors import AppError
from mapu_api.modules.access_control.dependencies import (
    get_authorized_booth_ids,
    require_any_role,
    require_permission,
)
from mapu_api.modules.access_control.policy import (
    PERM_GEOGRAPHY_READ,
    ROLE_ADMIN,
    ROLE_RESEARCHER,
)
from mapu_api.modules.identity.dependencies import AuthContext
from mapu_api.modules.intelligence.domain.metrics import METRIC_DEFINITIONS
from mapu_api.modules.intelligence.registry_service import (
    constituency_ids_for_booths,
    get_booth_registry,
    get_constituency_overview,
)
from mapu_api.modules.intelligence.schemas import (
    BoothCoverage,
    BoothRegistryResponse,
    CommunityIssuesResponse,
    ConstituencyOverviewResponse,
    ElectorSummaryResponse,
    HistoricalContextResponse,
    InsightsResponse,
    MetricDefinitionOut,
    OperationalCoverageResponse,
)
from mapu_api.modules.intelligence.services import (
    get_community_issues_report,
    get_elector_summary_report,
    get_evidence_based_insights,
    get_historical_context_report,
    get_operational_coverage_report,
)
from mapu_api.modules.organisation.models import Booth

router = APIRouter(prefix="/intelligence", tags=["Intelligence"])


def _validate_period(start: date | None, end: date | None, label: str = "period") -> None:
    if start is not None and end is not None and start > end:
        raise AppError(422, "INVALID_PERIOD", f"{label}_start must not be after {label}_end.")


def _scope_booths(
    db: Session,
    auth: AuthContext,
    constituency_id: UUID | None,
    booth_id: UUID | None,
) -> tuple[set[UUID], set[UUID]]:
    allowed = get_authorized_booth_ids(db, auth)
    if booth_id is not None:
        if booth_id not in allowed:
            raise AppError(403, "SCOPE_DENIED", "Booth is outside your authorised scope.")
        booth = db.get(Booth, booth_id)
        if booth is None or (constituency_id and booth.constituency_id != constituency_id):
            raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found in the requested scope.")
        return allowed, {booth_id}
    if not allowed:
        raise AppError(403, "SCOPE_DENIED", "No geographic scope is assigned to this account.")
    query = select(Booth.id).where(Booth.id.in_(allowed))
    if constituency_id is not None:
        query = query.where(Booth.constituency_id == constituency_id)
    scoped = set(db.scalars(query))
    if constituency_id is not None and not scoped:
        raise AppError(403, "SCOPE_DENIED", "Constituency is outside your authorised scope.")
    return allowed, scoped


def _coverage_report(
    *,
    constituency_id: UUID | None,
    booth_id: UUID | None,
    period_start: date | None,
    period_end: date | None,
    limit: int,
    offset: int,
    auth: AuthContext,
    db: Session,
) -> OperationalCoverageResponse:
    _validate_period(period_start, period_end, "period")
    allowed, scoped = _scope_booths(db, auth, constituency_id, booth_id)
    return get_operational_coverage_report(
        db,
        authorized_booth_ids=allowed,
        scoped_booth_ids=scoped,
        constituency_id=constituency_id,
        start=period_start,
        end=period_end,
        limit=limit,
        offset=offset,
    )


_auth_dependencies = [
    Depends(require_permission(PERM_GEOGRAPHY_READ)),
    Depends(require_any_role(ROLE_ADMIN, ROLE_RESEARCHER)),
]


@router.get(
    "/metrics/definitions",
    response_model=list[MetricDefinitionOut],
    dependencies=_auth_dependencies,
)
def metric_definitions() -> list[MetricDefinitionOut]:
    return [
        MetricDefinitionOut(
            metric_id=d.metric_id,
            domain=d.domain,
            label=d.label,
            definition=d.definition,
            numerator_label=d.numerator_label,
            denominator_label=d.denominator_label,
            unit=d.unit,
        )
        for d in METRIC_DEFINITIONS.values()
    ]


@router.get(
    "/overview", response_model=OperationalCoverageResponse, dependencies=_auth_dependencies
)
def overview(
    constituency_id: UUID | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> OperationalCoverageResponse:
    return _coverage_report(
        constituency_id=constituency_id,
        booth_id=None,
        period_start=period_start,
        period_end=period_end,
        limit=limit,
        offset=offset,
        auth=auth,
        db=db,
    )


@router.get(
    "/coverage", response_model=OperationalCoverageResponse, dependencies=_auth_dependencies
)
def coverage(
    constituency_id: UUID | None = None,
    booth_id: UUID | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> OperationalCoverageResponse:
    return _coverage_report(
        constituency_id=constituency_id,
        booth_id=booth_id,
        period_start=period_start,
        period_end=period_end,
        limit=limit,
        offset=offset,
        auth=auth,
        db=db,
    )


@router.get("/booths", response_model=list[BoothCoverage], dependencies=_auth_dependencies)
def booths(
    constituency_id: UUID | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> list[BoothCoverage]:
    return _coverage_report(
        constituency_id=constituency_id,
        booth_id=None,
        period_start=period_start,
        period_end=period_end,
        limit=limit,
        offset=offset,
        auth=auth,
        db=db,
    ).items


@router.get(
    "/assignment-progress",
    response_model=OperationalCoverageResponse,
    dependencies=_auth_dependencies,
)
def assignment_progress(
    constituency_id: UUID | None = None,
    booth_id: UUID | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> OperationalCoverageResponse:
    return _coverage_report(
        constituency_id=constituency_id,
        booth_id=booth_id,
        period_start=period_start,
        period_end=period_end,
        limit=limit,
        offset=offset,
        auth=auth,
        db=db,
    )


@router.get(
    "/survey-completion",
    response_model=OperationalCoverageResponse,
    dependencies=_auth_dependencies,
)
def survey_completion(
    constituency_id: UUID | None = None,
    booth_id: UUID | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> OperationalCoverageResponse:
    return _coverage_report(
        constituency_id=constituency_id,
        booth_id=booth_id,
        period_start=period_start,
        period_end=period_end,
        limit=limit,
        offset=offset,
        auth=auth,
        db=db,
    )


@router.get(
    "/community-issues",
    response_model=CommunityIssuesResponse,
    dependencies=_auth_dependencies,
)
def community_issues(
    constituency_id: UUID | None = None,
    booth_id: UUID | None = None,
    survey_version_id: UUID | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    compare_start: date | None = None,
    compare_end: date | None = None,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> CommunityIssuesResponse:
    _validate_period(period_start, period_end, "period")
    _validate_period(compare_start, compare_end, "compare")
    allowed, scoped = _scope_booths(db, auth, constituency_id, booth_id)
    return get_community_issues_report(
        db,
        authorized_booth_ids=allowed,
        scoped_booth_ids=scoped,
        constituency_id=constituency_id,
        booth_id=booth_id,
        survey_version_id=survey_version_id,
        start=period_start,
        end=period_end,
        compare_start=compare_start,
        compare_end=compare_end,
    )


@router.get(
    "/insights",
    response_model=InsightsResponse,
    dependencies=_auth_dependencies,
)
def insights(
    constituency_id: UUID | None = None,
    booth_id: UUID | None = None,
    survey_version_id: UUID | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    compare_start: date | None = None,
    compare_end: date | None = None,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> InsightsResponse:
    _validate_period(period_start, period_end, "period")
    _validate_period(compare_start, compare_end, "compare")
    allowed, scoped = _scope_booths(db, auth, constituency_id, booth_id)
    return get_evidence_based_insights(
        db,
        authorized_booth_ids=allowed,
        scoped_booth_ids=scoped,
        constituency_id=constituency_id,
        booth_id=booth_id,
        survey_version_id=survey_version_id,
        start=period_start,
        end=period_end,
        compare_start=compare_start,
        compare_end=compare_end,
    )


@router.get(
    "/historical-context",
    response_model=HistoricalContextResponse,
    dependencies=_auth_dependencies,
)
def historical_context(
    constituency_id: UUID | None = None,
    booth_id: UUID | None = None,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> HistoricalContextResponse:
    _allowed, scoped = _scope_booths(db, auth, constituency_id, booth_id)
    return get_historical_context_report(
        db,
        constituency_id=constituency_id,
        booth_id=booth_id,
        scoped_booth_ids=scoped,
    )


@router.get(
    "/elector-summary",
    response_model=ElectorSummaryResponse,
    dependencies=_auth_dependencies,
)
def elector_summary(
    constituency_id: UUID | None = None,
    roll_year: int | None = Query(default=None, ge=1950, le=2100),
    roll_type: Literal["draft", "final"] | None = None,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> ElectorSummaryResponse:
    _allowed, scoped = _scope_booths(db, auth, constituency_id, None)
    allowed_constituencies = set(
        db.scalars(select(Booth.constituency_id).where(Booth.id.in_(scoped)))
    )
    return get_elector_summary_report(
        db,
        allowed_constituency_ids=allowed_constituencies,
        constituency_id=constituency_id,
        roll_year=roll_year,
        roll_type=roll_type,
    )


@router.get(
    "/constituency-overview",
    response_model=ConstituencyOverviewResponse,
    dependencies=_auth_dependencies,
)
def constituency_overview(
    constituency_id: UUID | None = None,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> ConstituencyOverviewResponse:
    _allowed, scoped = _scope_booths(db, auth, constituency_id, None)
    return get_constituency_overview(
        db,
        allowed_constituency_ids=constituency_ids_for_booths(db, scoped),
        constituency_id=constituency_id,
    )


@router.get(
    "/booth-registry",
    response_model=BoothRegistryResponse,
    dependencies=_auth_dependencies,
)
def booth_registry(
    constituency_id: UUID | None = None,
    q: str | None = Query(default=None, max_length=120),
    status: Literal["active", "inactive"] | None = None,
    verification: Literal["source_referenced", "unreferenced"] | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> BoothRegistryResponse:
    _allowed, scoped = _scope_booths(db, auth, constituency_id, None)
    return get_booth_registry(
        db,
        allowed_constituency_ids=constituency_ids_for_booths(db, scoped),
        constituency_id=constituency_id,
        q=q,
        status=status,
        verification=verification,
        limit=limit,
        offset=offset,
    )
