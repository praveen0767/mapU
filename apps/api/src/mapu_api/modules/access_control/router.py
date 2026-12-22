from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.database import get_db
from mapu_api.core.errors import get_request_id
from mapu_api.modules.access_control.dependencies import require_permission
from mapu_api.modules.access_control.policy import PERM_ROLES_MANAGE, ROLE_PERMISSIONS
from mapu_api.modules.access_control.schemas import (
    GeographicScopeGrantRequest,
    GeographicScopeOut,
    RoleOut,
    UserRoleAssignRequest,
    UserRoleOut,
)
from mapu_api.modules.access_control.service import (
    assign_user_role,
    grant_geographic_scope,
    revoke_geographic_scope,
    revoke_user_role,
)
from mapu_api.modules.identity.dependencies import AuthContext, get_current_auth
from mapu_api.modules.identity.schemas import PrincipalOut, ScopeSummaryOut
from mapu_api.modules.organisation.models import Role, UserGeographicScope, UserRole

router = APIRouter(tags=["Access Control"])


@router.get("/access/me", response_model=PrincipalOut)
def get_my_access(auth: AuthContext = Depends(get_current_auth)) -> PrincipalOut:
    return PrincipalOut(
        id=auth.user.id,
        email=auth.user.email,
        display_name=auth.user.display_name,
        status=auth.user.status,
        roles=sorted(auth.roles),
        permissions=sorted(auth.permissions),
        scopes=[
            ScopeSummaryOut(
                id=s.id,
                constituency_id=s.constituency_id,
                booth_id=s.booth_id,
                expires_at=s.expires_at,
            )
            for s in auth.raw_scopes
        ],
        mfa_enabled=auth.mfa_enabled,
        mfa_verified=auth.session.mfa_verified,
    )


@router.get("/access/roles", response_model=list[RoleOut])
def list_roles(
    _auth: AuthContext = Depends(require_permission(PERM_ROLES_MANAGE)),
    db: Session = Depends(get_db),
) -> list[RoleOut]:
    roles = list(db.scalars(select(Role).order_by(Role.code)))
    return [
        RoleOut(
            code=r.code,
            description=r.description,
            permissions=list(ROLE_PERMISSIONS.get(r.code, ())),
        )
        for r in roles
    ]


@router.get("/users/{user_id}/roles", response_model=list[UserRoleOut])
def list_user_roles(
    user_id: UUID,
    _auth: AuthContext = Depends(require_permission(PERM_ROLES_MANAGE)),
    db: Session = Depends(get_db),
) -> list[UserRoleOut]:
    rows = list(
        db.scalars(
            select(UserRole)
            .where(UserRole.user_id == user_id, UserRole.revoked_at.is_(None))
            .order_by(UserRole.created_at)
        )
    )
    return [UserRoleOut.model_validate(r) for r in rows]


@router.post("/users/{user_id}/roles", response_model=UserRoleOut, status_code=201)
def add_user_role(
    user_id: UUID,
    payload: UserRoleAssignRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ROLES_MANAGE)),
    db: Session = Depends(get_db),
) -> UserRoleOut:
    grant = assign_user_role(
        db,
        actor_user_id=auth.user.id,
        target_user_id=user_id,
        role_code=payload.role_code,
        request_id=get_request_id(request),
    )
    return UserRoleOut.model_validate(grant)


@router.delete("/users/{user_id}/roles/{role_code}")
def remove_user_role(
    user_id: UUID,
    role_code: str,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ROLES_MANAGE)),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    revoke_user_role(
        db,
        actor_user_id=auth.user.id,
        target_user_id=user_id,
        role_code=role_code,
        request_id=get_request_id(request),
    )
    return {"status": "revoked"}


@router.get("/users/{user_id}/scopes", response_model=list[GeographicScopeOut])
def list_user_scopes(
    user_id: UUID,
    _auth: AuthContext = Depends(require_permission(PERM_ROLES_MANAGE)),
    db: Session = Depends(get_db),
) -> list[GeographicScopeOut]:
    rows = list(
        db.scalars(
            select(UserGeographicScope)
            .where(UserGeographicScope.user_id == user_id)
            .order_by(UserGeographicScope.created_at)
        )
    )
    return [GeographicScopeOut.model_validate(r) for r in rows]


@router.post("/users/{user_id}/scopes", response_model=GeographicScopeOut, status_code=201)
def add_user_scope(
    user_id: UUID,
    payload: GeographicScopeGrantRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ROLES_MANAGE)),
    db: Session = Depends(get_db),
) -> GeographicScopeOut:
    scope = grant_geographic_scope(
        db,
        actor_user_id=auth.user.id,
        target_user_id=user_id,
        constituency_id=payload.constituency_id,
        booth_id=payload.booth_id,
        expires_at=payload.expires_at,
        request_id=get_request_id(request),
    )
    return GeographicScopeOut.model_validate(scope)


@router.delete("/users/{user_id}/scopes/{scope_id}")
def remove_user_scope(
    user_id: UUID,
    scope_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_ROLES_MANAGE)),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    revoke_geographic_scope(
        db,
        actor_user_id=auth.user.id,
        target_user_id=user_id,
        scope_id=scope_id,
        request_id=get_request_id(request),
    )
    return {"status": "revoked"}
