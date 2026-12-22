from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from mapu_api.core.config import settings
from mapu_api.core.errors import AppError
from mapu_api.core.security import (
    build_totp_provisioning_uri,
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_opaque_token,
    generate_totp_secret,
    hash_password,
    hash_token,
    verify_password,
    verify_totp_code,
)
from mapu_api.modules.access_control.policy import ScopeGrant
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.identity.models import AuthRateLimitEvent, UserMfa, UserSession
from mapu_api.modules.organisation.models import (
    RolePermission,
    User,
    UserGeographicScope,
    UserRole,
)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def normalize_username(username: str) -> str:
    return " ".join(username.strip().split())


def normalize_login_identifier(identifier: str) -> str:
    return " ".join(identifier.strip().split()).lower()


def _rate_limit_identifier(email: str, client_ip: str) -> str:
    return hash_token(f"{normalize_login_identifier(email)}|{client_ip}")


def check_login_rate_limit(db: Session, email: str, client_ip: str) -> None:
    window_start = datetime.now(UTC) - timedelta(minutes=settings.login_rate_limit_window_minutes)
    ident = _rate_limit_identifier(email, client_ip)
    failures = db.scalar(
        select(func.count())
        .select_from(AuthRateLimitEvent)
        .where(
            AuthRateLimitEvent.identifier_hash == ident,
            AuthRateLimitEvent.success.is_(False),
            AuthRateLimitEvent.attempted_at >= window_start,
        )
    )
    if failures and failures >= settings.login_rate_limit_attempts:
        raise AppError(
            429,
            "RATE_LIMITED",
            "Too many failed sign-in attempts. Please wait and try again.",
        )


def record_login_attempt(db: Session, email: str, client_ip: str, *, success: bool) -> None:
    db.add(
        AuthRateLimitEvent(
            identifier_hash=_rate_limit_identifier(email, client_ip),
            success=success,
        )
    )
    db.flush()


def load_user_access_context(
    db: Session, user_id: UUID
) -> tuple[list[str], list[str], list[UserGeographicScope], bool]:
    now = datetime.now(UTC)
    roles = list(
        db.scalars(
            select(UserRole.role_code)
            .where(UserRole.user_id == user_id, UserRole.revoked_at.is_(None))
            .order_by(UserRole.role_code)
        )
    )
    permissions: list[str] = []
    if roles:
        permissions = list(
            db.scalars(
                select(RolePermission.permission_code)
                .where(RolePermission.role_code.in_(roles))
                .distinct()
                .order_by(RolePermission.permission_code)
            )
        )
    scopes = list(
        db.scalars(
            select(UserGeographicScope).where(
                UserGeographicScope.user_id == user_id,
                (UserGeographicScope.expires_at.is_(None)) | (UserGeographicScope.expires_at > now),
            )
        )
    )
    mfa_enabled = bool(
        db.scalar(
            select(UserMfa.is_enabled).where(
                UserMfa.user_id == user_id, UserMfa.is_enabled.is_(True)
            )
        )
    )
    return roles, permissions, scopes, mfa_enabled


def get_scope_grants(db: Session, user_id: UUID) -> list[ScopeGrant]:
    now = datetime.now(UTC)
    rows = db.scalars(
        select(UserGeographicScope).where(
            UserGeographicScope.user_id == user_id,
            (UserGeographicScope.expires_at.is_(None)) | (UserGeographicScope.expires_at > now),
        )
    )
    return [ScopeGrant(constituency_id=r.constituency_id, booth_id=r.booth_id) for r in rows]


def create_session(
    db: Session,
    *,
    user_id: UUID,
    mfa_verified: bool,
    device_label: str | None = None,
) -> tuple[UserSession, str, str]:
    raw_session_token = generate_opaque_token(32)
    raw_csrf_token = generate_opaque_token(24)
    ttl = settings.session_ttl_minutes if mfa_verified else settings.mfa_pending_ttl_minutes
    now = datetime.now(UTC)
    session = UserSession(
        user_id=user_id,
        token_hash=hash_token(raw_session_token),
        csrf_token_hash=hash_token(raw_csrf_token),
        mfa_verified=mfa_verified,
        expires_at=now + timedelta(minutes=ttl),
        last_seen_at=now,
        device_label=device_label[:160] if device_label else None,
    )
    db.add(session)
    db.flush()
    return session, raw_session_token, raw_csrf_token


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    client_ip: str,
    device_label: str | None,
    request_id: str,
) -> tuple[User, UserSession, str, str, bool]:
    norm_ident = normalize_login_identifier(email)
    check_login_rate_limit(db, norm_ident, client_ip)

    user = db.scalar(
        select(User).where(
            or_(
                func.lower(User.email) == norm_ident,
                func.lower(User.username) == norm_ident,
            )
        )
    )
    password_ok = verify_password(password, user.password_hash if user else None)

    if user is None or not password_ok or user.status != "active":
        record_login_attempt(db, norm_ident, client_ip, success=False)
        record_audit_event(
            db,
            actor_user_id=user.id if user else None,
            action="auth.login",
            target_type="user",
            target_id=user.id if user else None,
            outcome="failure",
            request_id=request_id,
        )
        db.commit()
        raise AppError(401, "INVALID_CREDENTIALS", "Invalid email or password.")

    record_login_attempt(db, norm_ident, client_ip, success=True)
    mfa_row = db.get(UserMfa, user.id)
    mfa_required = bool(mfa_row and mfa_row.is_enabled)

    session, raw_token, raw_csrf = create_session(
        db,
        user_id=user.id,
        mfa_verified=not mfa_required,
        device_label=device_label,
    )
    record_audit_event(
        db,
        actor_user_id=user.id,
        action="auth.login" if not mfa_required else "auth.login_mfa_pending",
        target_type="session",
        target_id=session.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return user, session, raw_token, raw_csrf, mfa_required


def verify_mfa_and_rotate_session(
    db: Session,
    *,
    current_session: UserSession,
    user: User,
    code: str,
    request_id: str,
) -> tuple[UserSession, str, str]:
    mfa_row = db.get(UserMfa, user.id)
    if mfa_row is None or not mfa_row.is_enabled:
        raise AppError(400, "MFA_NOT_ENABLED", "MFA is not enabled for this account.")

    secret = decrypt_totp_secret(mfa_row.totp_secret_encrypted)
    if not verify_totp_code(secret, code):
        record_audit_event(
            db,
            actor_user_id=user.id,
            action="auth.mfa_verify",
            target_type="session",
            target_id=current_session.id,
            outcome="failure",
            request_id=request_id,
        )
        db.commit()
        raise AppError(401, "INVALID_MFA_CODE", "Invalid authentication code.")

    now = datetime.now(UTC)
    current_session.revoked_at = now
    new_session, raw_token, raw_csrf = create_session(
        db,
        user_id=user.id,
        mfa_verified=True,
        device_label=current_session.device_label,
    )
    record_audit_event(
        db,
        actor_user_id=user.id,
        action="auth.mfa_verify",
        target_type="session",
        target_id=new_session.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    return new_session, raw_token, raw_csrf


def enroll_mfa(db: Session, *, user: User, request_id: str) -> tuple[str, str]:
    secret = generate_totp_secret()
    encrypted = encrypt_totp_secret(secret)
    existing = db.get(UserMfa, user.id)
    if existing:
        existing.totp_secret_encrypted = encrypted
        existing.is_enabled = False
        existing.enrolled_at = datetime.now(UTC)
        existing.verified_at = None
    else:
        db.add(
            UserMfa(
                user_id=user.id,
                totp_secret_encrypted=encrypted,
                is_enabled=False,
            )
        )
    record_audit_event(
        db,
        actor_user_id=user.id,
        action="auth.mfa_enroll_started",
        target_type="user",
        target_id=user.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    uri = build_totp_provisioning_uri(secret, user.email or user.username or str(user.id))
    return uri, f"{secret[:4]}...{secret[-4:]}"


def confirm_mfa_enrollment(db: Session, *, user: User, code: str, request_id: str) -> None:
    mfa_row = db.get(UserMfa, user.id)
    if mfa_row is None:
        raise AppError(400, "MFA_NOT_ENROLLED", "Start MFA enrollment before confirming.")
    secret = decrypt_totp_secret(mfa_row.totp_secret_encrypted)
    if not verify_totp_code(secret, code):
        record_audit_event(
            db,
            actor_user_id=user.id,
            action="auth.mfa_enroll_confirm",
            target_type="user",
            target_id=user.id,
            outcome="failure",
            request_id=request_id,
        )
        db.commit()
        raise AppError(400, "INVALID_MFA_CODE", "Invalid verification code.")
    mfa_row.is_enabled = True
    mfa_row.verified_at = datetime.now(UTC)
    record_audit_event(
        db,
        actor_user_id=user.id,
        action="auth.mfa_enabled",
        target_type="user",
        target_id=user.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()


def revoke_session(
    db: Session, *, session: UserSession, actor_user_id: UUID, request_id: str
) -> None:
    session.revoked_at = datetime.now(UTC)
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="auth.logout",
        target_type="session",
        target_id=session.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()


def revoke_all_user_sessions(
    db: Session,
    *,
    user_id: UUID,
    exclude_session_id: UUID | None = None,
) -> int:
    now = datetime.now(UTC)
    stmt = (
        update(UserSession)
        .where(
            and_(
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None),
                UserSession.id != exclude_session_id if exclude_session_id else True,
            )
        )
        .values(revoked_at=now)
    )
    result = db.execute(stmt)
    return int(result.rowcount or 0)


def change_own_password(
    db: Session,
    *,
    user: User,
    current_session_id: UUID,
    current_password: str,
    new_password: str,
    request_id: str,
) -> None:
    if not verify_password(current_password, user.password_hash):
        record_audit_event(
            db,
            actor_user_id=user.id,
            action="auth.password_change",
            target_type="user",
            target_id=user.id,
            outcome="failure",
            request_id=request_id,
        )
        db.commit()
        raise AppError(401, "INVALID_CREDENTIALS", "Current password is incorrect.")
    user.password_hash = hash_password(new_password)
    user.must_change_password = False
    revoke_all_user_sessions(db, user_id=user.id, exclude_session_id=current_session_id)
    record_audit_event(
        db,
        actor_user_id=user.id,
        action="auth.password_change",
        target_type="user",
        target_id=user.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()


def create_user_account(
    db: Session,
    *,
    actor_user_id: UUID,
    email: str | None = None,
    username: str | None = None,
    display_name: str,
    contact_phone: str | None = None,
    password: str | None,
    must_change_password: bool = False,
    status: str,
    request_id: str,
) -> User:
    norm_email = normalize_email(email) if email else None
    norm_username = normalize_username(username) if username else None
    if not norm_email and not norm_username:
        raise AppError(422, "LOGIN_ID_REQUIRED", "Either email or username is required.")
    if norm_email:
        existing = db.scalar(select(User).where(func.lower(User.email) == norm_email))
        if existing is not None:
            raise AppError(409, "DUPLICATE_EMAIL", "An account with this email already exists.")
    if norm_username:
        existing_u = db.scalar(
            select(User).where(func.lower(User.username) == norm_username.lower())
        )
        if existing_u is not None:
            raise AppError(
                409, "DUPLICATE_USERNAME", "An account with this username already exists."
            )
    if status == "active" and not password:
        raise AppError(
            422,
            "PASSWORD_REQUIRED",
            "Active accounts require an initial password.",
        )
    user = User(
        email=norm_email,
        username=norm_username,
        display_name=" ".join(display_name.strip().split()),
        contact_phone=contact_phone.strip() if contact_phone else None,
        password_hash=hash_password(password) if password else None,
        must_change_password=must_change_password,
        status=status,
    )
    db.add(user)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="user.created",
        target_type="user",
        target_id=user.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(user)
    return user


def deactivate_user_account(
    db: Session,
    *,
    actor_user_id: UUID,
    target_user_id: UUID,
    request_id: str,
) -> User:
    user = db.get(User, target_user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "User not found.")
    user.status = "deactivated"
    revoke_all_user_sessions(db, user_id=user.id)
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="user.deactivated",
        target_type="user",
        target_id=user.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(user)
    return user


def activate_user_account(
    db: Session,
    *,
    actor_user_id: UUID,
    target_user_id: UUID,
    request_id: str,
) -> User:
    user = db.get(User, target_user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "User not found.")
    if not user.password_hash:
        raise AppError(
            409,
            "PASSWORD_NOT_SET",
            "Set a password before activating this account.",
        )
    user.status = "active"
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="user.activated",
        target_type="user",
        target_id=user.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(user)
    return user


def admin_reset_user_password(
    db: Session,
    *,
    actor_user_id: UUID,
    target_user_id: UUID,
    new_password: str,
    request_id: str,
) -> User:
    user = db.get(User, target_user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "User not found.")
    user.password_hash = hash_password(new_password)
    revoke_all_user_sessions(db, user_id=user.id)
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="user.password_reset",
        target_type="user",
        target_id=user.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(user)
    return user
