from collections.abc import Callable
from uuid import UUID

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.access_control.policy import ROLE_FIELD_WORKER
from mapu_api.modules.assignments.models import (
    SurveyPhase,
    SurveyPhaseBooth,
    SurveyPhaseSurveyor,
)
from mapu_api.modules.identity.dependencies import AuthContext, get_current_auth
from mapu_api.modules.organisation.models import Booth


def require_permission(permission: str) -> Callable[..., AuthContext]:
    def _dep(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
        if permission not in auth.permissions:
            raise AppError(403, "FORBIDDEN", "Insufficient permissions for this action.")
        return auth

    return _dep


def require_any_role(*roles: str) -> Callable[..., AuthContext]:
    allowed = set(roles)

    def _dep(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
        if not (auth.roles & allowed):
            raise AppError(403, "FORBIDDEN", "Role is not authorised for this action.")
        return auth

    return _dep


def get_authorized_constituency_ids(auth: AuthContext) -> set[UUID]:
    return {grant.constituency_id for grant in auth.scopes}


def get_authorized_booth_ids(db: Session, auth: AuthContext) -> set[UUID]:
    explicit_booths: set[UUID] = set()
    constituency_wide: set[UUID] = set()
    for grant in auth.scopes:
        if grant.booth_id is not None:
            explicit_booths.add(grant.booth_id)
        else:
            constituency_wide.add(grant.constituency_id)

    authorized = set(explicit_booths)
    if constituency_wide:
        rows = db.scalars(select(Booth.id).where(Booth.constituency_id.in_(constituency_wide)))
        authorized.update(rows)
    # Operational field-survey authorization comes from active SurveyPhase memberships
    # (SurveyPhaseSurveyor.status == 'active' AND SurveyPhase.status == 'active'),
    # unioned with any valid permanent UserGeographicScope grants above.
    # Historical BoothDailyAssignment rows remain for audit/history only.
    if ROLE_FIELD_WORKER in auth.roles:
        phase_booths = db.scalars(
            select(SurveyPhaseBooth.booth_id)
            .join(SurveyPhase, SurveyPhase.id == SurveyPhaseBooth.phase_id)
            .join(SurveyPhaseSurveyor, SurveyPhaseSurveyor.phase_id == SurveyPhase.id)
            .where(
                SurveyPhaseSurveyor.field_worker_id == auth.user.id,
                SurveyPhaseSurveyor.status == "active",
                SurveyPhase.status == "active",
            )
        )
        authorized.update(phase_booths)
    return authorized


def assert_constituency_in_scope(auth: AuthContext, constituency_id: UUID) -> None:
    if constituency_id not in get_authorized_constituency_ids(auth):
        raise AppError(403, "SCOPE_DENIED", "Constituency is outside your authorised scope.")


def assert_booth_in_scope(db: Session, auth: AuthContext, booth_id: UUID) -> None:
    if booth_id not in get_authorized_booth_ids(db, auth):
        raise AppError(403, "SCOPE_DENIED", "Booth is outside your authorised scope.")
