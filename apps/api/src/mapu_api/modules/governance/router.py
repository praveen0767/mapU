from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.database import get_db
from mapu_api.core.errors import get_request_id
from mapu_api.modules.access_control.dependencies import (
    get_authorized_booth_ids,
    require_any_role,
    require_permission,
)
from mapu_api.modules.access_control.policy import (
    PERM_AUDIT_READ,
    ROLE_ADMIN,
    ROLE_AUDITOR,
    ROLE_RESEARCHER,
)
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.governance.schemas import DataSourceStatusResponse, GovernanceSummaryResponse
from mapu_api.modules.governance.service import get_data_source_status, get_governance_summary
from mapu_api.modules.identity.dependencies import AuthContext, get_current_auth
from mapu_api.modules.organisation.models import Constituency

router = APIRouter(prefix="/governance", tags=["Governance"])


def _allowed_constituencies(db: Session, auth: AuthContext) -> set:
    """Oversight roles see every constituency's *metadata*; others only their scope."""
    if ROLE_ADMIN in auth.roles or ROLE_AUDITOR in auth.roles:
        return set(db.scalars(select(Constituency.id)))
    from mapu_api.modules.intelligence.registry_service import constituency_ids_for_booths

    return constituency_ids_for_booths(db, get_authorized_booth_ids(db, auth))


@router.get(
    "/data-sources",
    response_model=DataSourceStatusResponse,
    dependencies=[Depends(require_any_role(ROLE_ADMIN, ROLE_AUDITOR, ROLE_RESEARCHER))],
)
def data_sources(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> DataSourceStatusResponse:
    return get_data_source_status(db, allowed_constituency_ids=_allowed_constituencies(db, auth))


@router.get(
    "/summary",
    response_model=GovernanceSummaryResponse,
    dependencies=[Depends(require_any_role(ROLE_ADMIN, ROLE_AUDITOR))],
)
def governance_summary(
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_AUDIT_READ)),
    db: Session = Depends(get_db),
) -> GovernanceSummaryResponse:
    result = get_governance_summary(db, allowed_constituency_ids=_allowed_constituencies(db, auth))
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="governance.summary_viewed",
        target_type="governance",
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()
    return result
