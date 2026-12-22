from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.core.config import settings
from mapu_api.core.database import get_db
from mapu_api.core.errors import AppError, get_request_id
from mapu_api.modules.access_control.dependencies import require_permission
from mapu_api.modules.access_control.policy import (
    PERM_USERS_MANAGE,
    PERM_USERS_READ_METADATA,
    ROLE_ADMIN,
)
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.identity.dependencies import (
    AuthContext,
    get_current_auth,
    get_mfa_pending_or_active_auth,
)
from mapu_api.modules.identity.schemas import (
    AdminResetPasswordRequest,
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    MfaConfirmRequest,
    MfaEnrollResponse,
    MfaVerifyRequest,
    PrincipalOut,
    ScopeSummaryOut,
    SessionOut,
    UserCreateRequest,
    UserListOut,
    UserOut,
    UserUpdateRequest,
)
from mapu_api.modules.identity.service import (
    activate_user_account,
    admin_reset_user_password,
    authenticate_user,
    change_own_password,
    confirm_mfa_enrollment,
    create_user_account,
    deactivate_user_account,
    enroll_mfa,
    load_user_access_context,
    revoke_all_user_sessions,
    revoke_session,
    verify_mfa_and_rotate_session,
)
from mapu_api.modules.organisation.models import User, UserRole

auth_router = APIRouter(prefix="/auth", tags=["Identity"])
users_router = APIRouter(prefix="/users", tags=["Users"])


def _set_auth_cookies(
    response: Response,
    *,
    raw_session_token: str,
    raw_csrf_token: str,
    max_age_seconds: int,
) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session_token,
        httponly=True,
        secure=settings.is_cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=max_age_seconds,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=raw_csrf_token,
        httponly=False,
        secure=settings.is_cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=max_age_seconds,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    response.delete_cookie(key=settings.csrf_cookie_name, path="/")


def _build_principal_out(db: Session, user: User, *, mfa_verified: bool) -> PrincipalOut:
    roles, permissions, raw_scopes, mfa_enabled = load_user_access_context(db, user.id)
    return PrincipalOut(
        id=user.id,
        email=user.email,
        username=user.username,
        display_name=user.display_name,
        status=user.status,
        must_change_password=user.must_change_password,
        roles=roles,
        permissions=permissions,
        scopes=[
            ScopeSummaryOut(
                id=s.id,
                constituency_id=s.constituency_id,
                booth_id=s.booth_id,
                expires_at=s.expires_at,
            )
            for s in raw_scopes
        ],
        mfa_enabled=mfa_enabled,
        mfa_verified=mfa_verified,
    )


@auth_router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    client_ip = request.client.host if request.client else "unknown"
    user, session, raw_token, raw_csrf, mfa_required = authenticate_user(
        db,
        email=payload.identifier or payload.email or "",
        password=payload.password,
        client_ip=client_ip,
        device_label=payload.device_label,
        request_id=get_request_id(request),
    )
    ttl_seconds = (
        settings.mfa_pending_ttl_minutes * 60 if mfa_required else settings.session_ttl_minutes * 60
    )
    _set_auth_cookies(
        response,
        raw_session_token=raw_token,
        raw_csrf_token=raw_csrf,
        max_age_seconds=ttl_seconds,
    )
    return LoginResponse(
        mfa_required=mfa_required,
        user=_build_principal_out(db, user, mfa_verified=session.mfa_verified),
    )


@auth_router.post("/mfa", response_model=SessionOut)
def verify_mfa(
    payload: MfaVerifyRequest,
    request: Request,
    response: Response,
    auth: AuthContext = Depends(get_mfa_pending_or_active_auth),
    db: Session = Depends(get_db),
) -> SessionOut:
    new_session, raw_token, raw_csrf = verify_mfa_and_rotate_session(
        db,
        current_session=auth.session,
        user=auth.user,
        code=payload.code,
        request_id=get_request_id(request),
    )
    _set_auth_cookies(
        response,
        raw_session_token=raw_token,
        raw_csrf_token=raw_csrf,
        max_age_seconds=settings.session_ttl_minutes * 60,
    )
    return SessionOut(
        session_id=new_session.id,
        expires_at=new_session.expires_at,
        mfa_verified=new_session.mfa_verified,
        user=_build_principal_out(db, auth.user, mfa_verified=True),
    )


@auth_router.post("/mfa/enroll", response_model=MfaEnrollResponse)
def start_mfa_enroll(
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> MfaEnrollResponse:
    uri, preview = enroll_mfa(db, user=auth.user, request_id=get_request_id(request))
    return MfaEnrollResponse(provisioning_uri=uri, secret_preview=preview)


@auth_router.post("/mfa/confirm")
def confirm_mfa(
    payload: MfaConfirmRequest,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    confirm_mfa_enrollment(
        db, user=auth.user, code=payload.code, request_id=get_request_id(request)
    )
    return {"status": "mfa_enabled"}


@auth_router.get("/session", response_model=SessionOut)
def get_session(
    auth: AuthContext = Depends(get_mfa_pending_or_active_auth),
    db: Session = Depends(get_db),
) -> SessionOut:
    db.commit()
    return SessionOut(
        session_id=auth.session.id,
        expires_at=auth.session.expires_at,
        mfa_verified=auth.session.mfa_verified,
        user=_build_principal_out(db, auth.user, mfa_verified=auth.session.mfa_verified),
    )


@auth_router.post("/logout")
def logout(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(get_mfa_pending_or_active_auth),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    revoke_session(
        db,
        session=auth.session,
        actor_user_id=auth.user.id,
        request_id=get_request_id(request),
    )
    _clear_auth_cookies(response)
    return {"status": "logged_out"}


@auth_router.delete("/sessions")
def revoke_all_sessions(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    count = revoke_all_user_sessions(db, user_id=auth.user.id)
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="auth.sessions_revoked_all",
        target_type="user",
        target_id=auth.user.id,
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()
    _clear_auth_cookies(response)
    return {"revoked": count}


@auth_router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    change_own_password(
        db,
        user=auth.user,
        current_session_id=auth.session.id,
        current_password=payload.current_password,
        new_password=payload.new_password,
        request_id=get_request_id(request),
    )
    return {"status": "password_changed"}


@users_router.get("", response_model=UserListOut)
def list_users(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: str | None = Query(default=None),
    auth: AuthContext = Depends(require_permission(PERM_USERS_READ_METADATA)),
    db: Session = Depends(get_db),
) -> UserListOut:
    stmt = select(User)
    count_stmt = select(func.count()).select_from(User)
    if status:
        stmt = stmt.where(User.status == status)
        count_stmt = count_stmt.where(User.status == status)
    total = int(db.scalar(count_stmt) or 0)
    users = list(db.scalars(stmt.order_by(User.created_at.desc()).offset(offset).limit(limit)))
    user_ids = [u.id for u in users]
    role_map: dict[UUID, list[str]] = {uid: [] for uid in user_ids}
    if user_ids:
        rows = db.execute(
            select(UserRole.user_id, UserRole.role_code).where(
                UserRole.user_id.in_(user_ids), UserRole.revoked_at.is_(None)
            )
        )
        for uid, rcode in rows:
            role_map[uid].append(rcode)
    is_admin = ROLE_ADMIN in auth.roles
    items = [
        UserOut(
            id=u.id,
            email=u.email,
            username=u.username,
            display_name=u.display_name,
            contact_phone=u.contact_phone if is_admin else None,
            must_change_password=u.must_change_password,
            status=u.status,
            created_at=u.created_at,
            updated_at=u.updated_at,
            roles=sorted(role_map.get(u.id, [])),
        )
        for u in users
    ]
    return UserListOut(items=items, total=total, limit=limit, offset=offset)


@users_router.post("", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> UserOut:
    user = create_user_account(
        db,
        actor_user_id=auth.user.id,
        email=payload.email,
        username=payload.username,
        display_name=payload.display_name,
        contact_phone=payload.contact_phone if ROLE_ADMIN in auth.roles else None,
        password=payload.password,
        must_change_password=payload.must_change_password,
        status=payload.status,
        request_id=get_request_id(request),
    )
    return UserOut(
        id=user.id,
        email=user.email,
        username=user.username,
        display_name=user.display_name,
        contact_phone=user.contact_phone if ROLE_ADMIN in auth.roles else None,
        must_change_password=user.must_change_password,
        status=user.status,
        created_at=user.created_at,
        updated_at=user.updated_at,
        roles=[],
    )


@users_router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: UUID,
    payload: UserUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> UserOut:
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "User not found.")
    if payload.display_name is not None:
        user.display_name = payload.display_name.strip()
    if payload.contact_phone is not None:
        if ROLE_ADMIN not in auth.roles:
            raise AppError(
                403, "FORBIDDEN", "Only Company Admin may update surveyor contact numbers."
            )
        user.contact_phone = payload.contact_phone.strip() or None
    if payload.status is not None and payload.status != user.status:
        if payload.status == "deactivated":
            user = deactivate_user_account(
                db,
                actor_user_id=auth.user.id,
                target_user_id=user_id,
                request_id=get_request_id(request),
            )
        elif payload.status == "active":
            user = activate_user_account(
                db,
                actor_user_id=auth.user.id,
                target_user_id=user_id,
                request_id=get_request_id(request),
            )
        else:
            user.status = payload.status
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="user.updated",
        target_type="user",
        target_id=user.id,
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()
    db.refresh(user)
    roles, _, _, _ = load_user_access_context(db, user.id)
    return UserOut(
        id=user.id,
        email=user.email,
        username=user.username,
        display_name=user.display_name,
        contact_phone=user.contact_phone if ROLE_ADMIN in auth.roles else None,
        must_change_password=user.must_change_password,
        status=user.status,
        created_at=user.created_at,
        updated_at=user.updated_at,
        roles=roles,
    )


@users_router.post("/{user_id}/deactivate", response_model=UserOut)
def deactivate_user(
    user_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> UserOut:
    user = deactivate_user_account(
        db,
        actor_user_id=auth.user.id,
        target_user_id=user_id,
        request_id=get_request_id(request),
    )
    roles, _, _, _ = load_user_access_context(db, user.id)
    return UserOut(
        id=user.id,
        email=user.email,
        username=user.username,
        display_name=user.display_name,
        contact_phone=user.contact_phone if ROLE_ADMIN in auth.roles else None,
        must_change_password=user.must_change_password,
        status=user.status,
        created_at=user.created_at,
        updated_at=user.updated_at,
        roles=roles,
    )


@users_router.post("/{user_id}/activate", response_model=UserOut)
def activate_user(
    user_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> UserOut:
    user = activate_user_account(
        db,
        actor_user_id=auth.user.id,
        target_user_id=user_id,
        request_id=get_request_id(request),
    )
    roles, _, _, _ = load_user_access_context(db, user.id)
    return UserOut(
        id=user.id,
        email=user.email,
        username=user.username,
        display_name=user.display_name,
        contact_phone=user.contact_phone if ROLE_ADMIN in auth.roles else None,
        must_change_password=user.must_change_password,
        status=user.status,
        created_at=user.created_at,
        updated_at=user.updated_at,
        roles=roles,
    )


@users_router.post("/{user_id}/reset-password")
def admin_reset_password(
    user_id: UUID,
    payload: AdminResetPasswordRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    admin_reset_user_password(
        db,
        actor_user_id=auth.user.id,
        target_user_id=user_id,
        new_password=payload.new_password,
        request_id=get_request_id(request),
    )
    return {"status": "password_reset"}


@users_router.get("/{user_id}/sessions")
def list_user_sessions(
    user_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> list[dict]:
    """List non-secret session metadata for an internal account (never exposes token hashes)."""
    from datetime import UTC, datetime

    from mapu_api.modules.identity.models import UserSession

    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "User not found.")
    now = datetime.now(UTC)
    rows = list(
        db.scalars(
            select(UserSession)
            .where(UserSession.user_id == user_id)
            .order_by(UserSession.created_at.desc())
            .limit(25)
        )
    )
    return [
        {
            "id": str(s.id),
            "mfa_verified": s.mfa_verified,
            "device_label": s.device_label or "Web Browser",
            "created_at": s.created_at.isoformat(),
            "last_seen_at": s.last_seen_at.isoformat(),
            "expires_at": s.expires_at.isoformat(),
            "revoked_at": s.revoked_at.isoformat() if s.revoked_at else None,
            "is_active": s.revoked_at is None and s.expires_at > now,
            "is_current": s.id == auth.session.id,
        }
        for s in rows
    ]


@users_router.delete("/{user_id}/sessions/{session_id}")
def revoke_user_session(
    user_id: UUID,
    session_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Immediately revoke a single internal user session and write an audit event."""
    from datetime import UTC, datetime

    from mapu_api.modules.audit.service import record_audit_event
    from mapu_api.modules.identity.models import UserSession

    sess = db.scalar(
        select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user_id)
    )
    if sess is None:
        raise AppError(404, "SESSION_NOT_FOUND", "Session not found for this user.")
    if sess.revoked_at is None:
        sess.revoked_at = datetime.now(UTC)
        record_audit_event(
            db,
            actor_user_id=auth.user.id,
            action="session.revoked_by_admin",
            target_type="user_session",
            target_id=sess.id,
            outcome="success",
            request_id=get_request_id(request),
        )
        db.commit()
    return {"status": "revoked"}
