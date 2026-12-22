from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.core.database import get_db
from mapu_api.core.errors import get_request_id
from mapu_api.modules.access_control.dependencies import require_permission
from mapu_api.modules.access_control.policy import PERM_AUDIT_READ
from mapu_api.modules.audit.schemas import AuditEventListOut, AuditEventOut
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.identity.dependencies import AuthContext
from mapu_api.modules.organisation.models import AuditEvent

router = APIRouter(prefix="/audit-events", tags=["Audit"])


@router.get("", response_model=AuditEventListOut)
def list_audit_events(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    action: str | None = Query(default=None),
    target_type: str | None = Query(default=None),
    outcome: str | None = Query(default=None),
    auth: AuthContext = Depends(require_permission(PERM_AUDIT_READ)),
    db: Session = Depends(get_db),
) -> AuditEventListOut:
    # FR-016: audit log access itself is audited
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="audit.queried",
        target_type="audit_events",
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()

    stmt = select(AuditEvent)
    count_stmt = select(func.count()).select_from(AuditEvent)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
        count_stmt = count_stmt.where(AuditEvent.action == action)
    if target_type:
        stmt = stmt.where(AuditEvent.target_type == target_type)
        count_stmt = count_stmt.where(AuditEvent.target_type == target_type)
    if outcome:
        stmt = stmt.where(AuditEvent.outcome == outcome)
        count_stmt = count_stmt.where(AuditEvent.outcome == outcome)

    total = int(db.scalar(count_stmt) or 0)
    rows = list(
        db.scalars(stmt.order_by(AuditEvent.occurred_at.desc()).offset(offset).limit(limit))
    )
    return AuditEventListOut(
        items=[AuditEventOut.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
