from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.access_control.policy import ALL_ROLES
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)


def assign_user_role(
    db: Session,
    *,
    actor_user_id: UUID,
    target_user_id: UUID,
    role_code: str,
    request_id: str,
) -> UserRole:
    norm_role = role_code.strip().upper()
    if norm_role not in ALL_ROLES:
        raise AppError(400, "INVALID_ROLE", "Unsupported role code.")
    user = db.get(User, target_user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "User not found.")

    existing = db.scalar(
        select(UserRole).where(
            UserRole.user_id == target_user_id,
            UserRole.role_code == norm_role,
            UserRole.revoked_at.is_(None),
        )
    )
    if existing is not None:
        raise AppError(409, "ROLE_ALREADY_ASSIGNED", "User already holds this active role.")

    grant = UserRole(
        user_id=target_user_id,
        role_code=norm_role,
        assigned_by=actor_user_id,
    )
    db.add(grant)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="access.role_assigned",
        target_type="user",
        target_id=target_user_id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(grant)
    return grant


def revoke_user_role(
    db: Session,
    *,
    actor_user_id: UUID,
    target_user_id: UUID,
    role_code: str,
    request_id: str,
) -> None:
    norm_role = role_code.strip().upper()
    existing = db.scalar(
        select(UserRole).where(
            UserRole.user_id == target_user_id,
            UserRole.role_code == norm_role,
            UserRole.revoked_at.is_(None),
        )
    )
    if existing is None:
        raise AppError(404, "ROLE_NOT_ASSIGNED", "Active role assignment not found.")

    existing.revoked_at = datetime.now(UTC)
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="access.role_revoked",
        target_type="user",
        target_id=target_user_id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()


def grant_geographic_scope(
    db: Session,
    *,
    actor_user_id: UUID,
    target_user_id: UUID,
    constituency_id: UUID,
    booth_id: UUID | None,
    expires_at: datetime | None,
    request_id: str,
) -> UserGeographicScope:
    user = db.get(User, target_user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "User not found.")
    constituency = db.get(Constituency, constituency_id)
    if constituency is None:
        raise AppError(404, "CONSTITUENCY_NOT_FOUND", "Constituency not found.")
    if booth_id is not None:
        booth = db.get(Booth, booth_id)
        if booth is None or booth.constituency_id != constituency_id:
            raise AppError(
                400,
                "INVALID_BOOTH_SCOPE",
                "Booth does not exist in the specified constituency.",
            )

    existing = db.scalar(
        select(UserGeographicScope).where(
            UserGeographicScope.user_id == target_user_id,
            UserGeographicScope.constituency_id == constituency_id,
            UserGeographicScope.booth_id == booth_id
            if booth_id is not None
            else UserGeographicScope.booth_id.is_(None),
        )
    )
    if existing is not None:
        raise AppError(409, "SCOPE_ALREADY_EXISTS", "Geographic scope already granted.")

    scope = UserGeographicScope(
        user_id=target_user_id,
        constituency_id=constituency_id,
        booth_id=booth_id,
        granted_by=actor_user_id,
        expires_at=expires_at,
    )
    db.add(scope)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="access.scope_granted",
        target_type="user",
        target_id=target_user_id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(scope)
    return scope


def revoke_geographic_scope(
    db: Session,
    *,
    actor_user_id: UUID,
    target_user_id: UUID,
    scope_id: UUID,
    request_id: str,
) -> None:
    scope = db.get(UserGeographicScope, scope_id)
    if scope is None or scope.user_id != target_user_id:
        raise AppError(404, "SCOPE_NOT_FOUND", "Geographic scope not found.")
    db.delete(scope)
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="access.scope_revoked",
        target_type="user",
        target_id=target_user_id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
