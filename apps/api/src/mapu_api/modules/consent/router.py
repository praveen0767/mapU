from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from mapu_api.core.database import get_db
from mapu_api.core.errors import get_request_id
from mapu_api.modules.access_control.dependencies import (
    get_authorized_booth_ids,
    require_permission,
)
from mapu_api.modules.access_control.policy import PERM_CONSENT_RECORD, PERM_SURVEYS_READ
from mapu_api.modules.consent.schemas import (
    ConsentRecordOut,
    ConsentRecordRequest,
    ConsentVersionOut,
)
from mapu_api.modules.consent.service import (
    get_active_consent_version,
    record_consent_disposition,
)
from mapu_api.modules.identity.dependencies import AuthContext

router = APIRouter(prefix="/consent", tags=["Consent"])


@router.get("/active", response_model=ConsentVersionOut)
def get_active_consent(
    _auth: AuthContext = Depends(require_permission(PERM_SURVEYS_READ)),
    db: Session = Depends(get_db),
) -> ConsentVersionOut:
    cv = get_active_consent_version(db)
    return ConsentVersionOut.model_validate(cv)


@router.post("/record", response_model=ConsentRecordOut, status_code=201)
def record_consent(
    payload: ConsentRecordRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_CONSENT_RECORD)),
    db: Session = Depends(get_db),
) -> ConsentRecordOut:
    authorized_booths = get_authorized_booth_ids(db, auth)
    disposition = record_consent_disposition(
        db,
        field_worker_id=auth.user.id,
        authorized_booths=authorized_booths,
        assignment_id=payload.assignment_id,
        consent_version_id=payload.consent_version_id,
        outcome=payload.outcome,
        request_id=get_request_id(request),
    )
    return ConsentRecordOut.model_validate(disposition)
