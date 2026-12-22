"""FastAPI router for controlled non-identifying data import batches."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from mapu_api.core.database import get_db
from mapu_api.core.errors import AppError, get_request_id
from mapu_api.modules.access_control.dependencies import (
    assert_constituency_in_scope,
    get_authorized_constituency_ids,
    require_any_role,
)
from mapu_api.modules.access_control.policy import ROLE_ADMIN, ROLE_AUDITOR, ROLE_RESEARCHER
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.identity.dependencies import AuthContext, get_current_auth
from mapu_api.modules.imports.schemas import (
    DatasetType,
    ImportBatchListOut,
    ImportBatchOut,
    ImportQualitySummaryOut,
    ImportStatus,
    ImportValidateRequest,
)
from mapu_api.modules.imports.service import (
    approve_and_commit_batch,
    get_import_quality_summary,
    list_import_batches,
    rollback_batch,
    validate_and_stage_import,
)

router = APIRouter(prefix="/imports", tags=["Imports"])


def _scope_constituencies(auth: AuthContext) -> set[UUID] | None:
    if ROLE_ADMIN in auth.roles or ROLE_AUDITOR in auth.roles:
        return None
    return get_authorized_constituency_ids(auth)


@router.get(
    "",
    response_model=ImportBatchListOut,
    dependencies=[Depends(require_any_role(ROLE_ADMIN, ROLE_RESEARCHER, ROLE_AUDITOR))],
)
def get_imports(
    constituency_id: UUID | None = None,
    dataset_type: DatasetType | None = None,
    status: ImportStatus | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> ImportBatchListOut:
    allowed = _scope_constituencies(auth)
    if constituency_id is not None and allowed is not None and constituency_id not in allowed:
        raise AppError(403, "SCOPE_DENIED", "Constituency is outside your authorised scope.")
    return list_import_batches(
        db,
        allowed_constituency_ids=allowed,
        constituency_id=constituency_id,
        dataset_type=dataset_type,
        status=status,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/quality",
    response_model=ImportQualitySummaryOut,
    dependencies=[Depends(require_any_role(ROLE_ADMIN, ROLE_RESEARCHER, ROLE_AUDITOR))],
)
def import_quality(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> ImportQualitySummaryOut:
    return get_import_quality_summary(db, allowed_constituency_ids=_scope_constituencies(auth))


@router.post(
    "/validate",
    response_model=ImportBatchOut,
    status_code=201,
    dependencies=[Depends(require_any_role(ROLE_ADMIN, ROLE_RESEARCHER))],
)
def validate_import(
    payload: ImportValidateRequest,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> ImportBatchOut:
    if ROLE_ADMIN not in auth.roles:
        assert_constituency_in_scope(auth, payload.constituency_id)
    out = validate_and_stage_import(db, payload=payload, actor_user_id=auth.user.id)
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="import.validated",
        target_type="import_batch",
        target_id=out.id,
        outcome="success" if out.status == "READY_FOR_APPROVAL" else "failed",
        request_id=get_request_id(request),
    )
    db.commit()
    return out


@router.post(
    "/{batch_id}/approve-and-commit",
    response_model=ImportBatchOut,
    dependencies=[Depends(require_any_role(ROLE_ADMIN))],
)
def commit_import(
    batch_id: UUID,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> ImportBatchOut:
    out = approve_and_commit_batch(db, batch_id=batch_id, approver_user_id=auth.user.id)
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="import.committed",
        target_type="import_batch",
        target_id=out.id,
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()
    return out


@router.post(
    "/{batch_id}/rollback",
    response_model=ImportBatchOut,
    dependencies=[Depends(require_any_role(ROLE_ADMIN))],
)
def rollback_import(
    batch_id: UUID,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> ImportBatchOut:
    out = rollback_batch(db, batch_id=batch_id, actor_user_id=auth.user.id)
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="import.rolled_back",
        target_type="import_batch",
        target_id=out.id,
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()
    return out
