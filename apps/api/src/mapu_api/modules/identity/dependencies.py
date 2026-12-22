from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.config import settings
from mapu_api.core.database import get_db
from mapu_api.core.errors import AppError
from mapu_api.core.security import constant_time_equals, hash_token
from mapu_api.modules.access_control.policy import ScopeGrant
from mapu_api.modules.identity.models import UserSession
from mapu_api.modules.identity.service import load_user_access_context
from mapu_api.modules.organisation.models import User

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@dataclass
class AuthContext:
    user: User
    session: UserSession
    roles: set[str]
    permissions: set[str]
    scopes: list[ScopeGrant]
    raw_scopes: list
    mfa_enabled: bool


def _resolve_session_and_user(
    request: Request,
    db: Session,
    *,
    allow_mfa_pending: bool = False,
) -> AuthContext:
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise AppError(401, "UNAUTHENTICATED", "Authentication required.")

    token_digest = hash_token(raw_token)
    session = db.scalar(select(UserSession).where(UserSession.token_hash == token_digest))
    now = datetime.now(UTC)
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise AppError(401, "SESSION_INVALID", "Session is invalid or expired.")

    if request.method in _UNSAFE_METHODS:
        csrf_header = request.headers.get("X-CSRF-Token")
        csrf_cookie = request.cookies.get(settings.csrf_cookie_name)
        if (
            not csrf_header
            or not csrf_cookie
            or not constant_time_equals(csrf_header, csrf_cookie)
            or not constant_time_equals(hash_token(csrf_header), session.csrf_token_hash)
        ):
            raise AppError(403, "CSRF_FAILED", "CSRF token validation failed.")

    user = db.get(User, session.user_id)
    if user is None or user.status != "active":
        raise AppError(401, "ACCOUNT_INACTIVE", "Account is not active.")

    if not allow_mfa_pending and not session.mfa_verified:
        raise AppError(403, "MFA_REQUIRED", "Multi-factor authentication verification required.")

    session.last_seen_at = now
    db.flush()

    roles, permissions, raw_scopes, mfa_enabled = load_user_access_context(db, user.id)
    scopes = [
        ScopeGrant(constituency_id=s.constituency_id, booth_id=s.booth_id) for s in raw_scopes
    ]
    return AuthContext(
        user=user,
        session=session,
        roles=set(roles),
        permissions=set(permissions),
        scopes=scopes,
        raw_scopes=raw_scopes,
        mfa_enabled=mfa_enabled,
    )


def get_current_auth(
    request: Request,
    db: Session = Depends(get_db),
) -> AuthContext:
    return _resolve_session_and_user(request, db, allow_mfa_pending=False)


def get_mfa_pending_or_active_auth(
    request: Request,
    db: Session = Depends(get_db),
) -> AuthContext:
    return _resolve_session_and_user(request, db, allow_mfa_pending=True)
