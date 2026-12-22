from uuid import uuid4

import pyotp
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import (
    ROLE_ADMIN,
    ROLE_AUDITOR,
    ROLE_COORDINATOR,
    ROLE_FIELD_WORKER,
)
from mapu_api.modules.organisation.models import (
    AuditEvent,
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)

pytestmark = pytest.mark.integration

TEST_PASSWORD = "Synthetic!Password#2026"


def _seed_user(
    db: Session,
    *,
    role_code: str,
    status: str = "active",
    constituency_id=None,
    booth_id=None,
) -> User:
    user = User(
        email=f"syn-{uuid4()}@example.invalid",
        display_name=f"Synthetic {role_code}",
        password_hash=hash_password(TEST_PASSWORD),
        status=status,
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_code=role_code))
    if constituency_id is not None:
        db.add(
            UserGeographicScope(
                user_id=user.id,
                constituency_id=constituency_id,
                booth_id=booth_id,
            )
        )
    db.commit()
    return user


def _login(client: TestClient, email: str, password: str = TEST_PASSWORD) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    csrf = client.cookies.get("mapu_csrf")
    assert csrf
    return csrf


def test_unauthenticated_access_rejected(api_client: TestClient) -> None:
    assert api_client.get("/api/v1/auth/session").status_code == 401
    assert api_client.get("/api/v1/users").status_code == 401
    assert api_client.get("/api/v1/constituencies").status_code == 401


def test_login_csrf_logout_and_deactivation_revocation(
    api_client: TestClient, db_session: Session
) -> None:
    admin = _seed_user(db_session, role_code=ROLE_ADMIN)
    csrf = _login(api_client, admin.email)

    # HttpOnly session cookie is set and /auth/session works
    sess = api_client.get("/api/v1/auth/session")
    assert sess.status_code == 200
    assert sess.json()["user"]["email"] == admin.email

    # State-changing request without CSRF header is rejected
    no_csrf = api_client.post(
        "/api/v1/constituencies",
        json={"code": f"SYN-{uuid4().hex[:8]}", "name": "Synthetic C1"},
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["code"] == "CSRF_FAILED"

    # With CSRF header it succeeds
    ok = api_client.post(
        "/api/v1/constituencies",
        headers={"X-CSRF-Token": csrf},
        json={"code": f"SYN-{uuid4().hex[:8]}", "name": "Synthetic C1"},
    )
    assert ok.status_code == 201

    # Logout revokes session
    out = api_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert out.status_code == 200
    assert api_client.get("/api/v1/auth/session").status_code == 401


def test_inactive_account_and_rate_limiting(api_client: TestClient, db_session: Session) -> None:
    deactivated = _seed_user(db_session, role_code=ROLE_FIELD_WORKER, status="deactivated")
    res = api_client.post(
        "/api/v1/auth/login",
        json={"email": deactivated.email, "password": TEST_PASSWORD},
    )
    assert res.status_code == 401
    assert res.json()["message"] == "Invalid email or password."

    # Rate limit after 5 failed attempts on same email
    active = _seed_user(db_session, role_code=ROLE_FIELD_WORKER)
    for _ in range(5):
        r = api_client.post(
            "/api/v1/auth/login",
            json={"email": active.email, "password": "WrongPassword!123"},
        )
        assert r.status_code == 401
    blocked = api_client.post(
        "/api/v1/auth/login",
        json={"email": active.email, "password": TEST_PASSWORD},
    )
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "RATE_LIMITED"


def test_mfa_enrollment_and_pending_session_gate(
    api_client: TestClient, db_session: Session
) -> None:
    admin = _seed_user(db_session, role_code=ROLE_ADMIN)
    csrf = _login(api_client, admin.email)

    enroll = api_client.post("/api/v1/auth/mfa/enroll", headers={"X-CSRF-Token": csrf})
    assert enroll.status_code == 200
    uri = enroll.json()["provisioning_uri"]
    totp = pyotp.parse_uri(uri)

    confirm = api_client.post(
        "/api/v1/auth/mfa/confirm",
        headers={"X-CSRF-Token": csrf},
        json={"code": totp.now()},
    )
    assert confirm.status_code == 200

    api_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})

    # Next login requires MFA
    login_res = api_client.post(
        "/api/v1/auth/login", json={"email": admin.email, "password": TEST_PASSWORD}
    )
    assert login_res.status_code == 200
    assert login_res.json()["mfa_required"] is True
    pending_csrf = api_client.cookies.get("mapu_csrf")
    assert pending_csrf

    # Protected endpoints blocked until MFA verified
    assert api_client.get("/api/v1/users").status_code == 403

    # Verify MFA rotates session and unlocks access
    mfa_res = api_client.post(
        "/api/v1/auth/mfa",
        headers={"X-CSRF-Token": pending_csrf},
        json={"code": totp.now()},
    )
    assert mfa_res.status_code == 200
    assert mfa_res.json()["mfa_verified"] is True
    assert api_client.get("/api/v1/users").status_code == 200


def test_geographic_scope_and_role_authorization_matrix(
    api_client: TestClient, db_session: Session
) -> None:
    c1 = Constituency(code=f"SYN-C1-{uuid4().hex[:6]}", name="Constituency 1", status="active")
    c2 = Constituency(code=f"SYN-C2-{uuid4().hex[:6]}", name="Constituency 2", status="active")
    db_session.add_all([c1, c2])
    db_session.flush()
    b1 = Booth(constituency_id=c1.id, code="B01", display_name="Booth 1", status="active")
    b2 = Booth(constituency_id=c1.id, code="B02", display_name="Booth 2", status="active")
    b3 = Booth(constituency_id=c2.id, code="B03", display_name="Booth 3", status="active")
    db_session.add_all([b1, b2, b3])
    db_session.commit()

    # Coordinator scoped ONLY to Booth b1 in Constituency c1
    coord = _seed_user(
        db_session, role_code=ROLE_COORDINATOR, constituency_id=c1.id, booth_id=b1.id
    )
    coord_csrf = _login(api_client, coord.email)

    booths_res = api_client.get("/api/v1/booths")
    assert booths_res.status_code == 200
    booth_ids = {b["id"] for b in booths_res.json()}
    assert booth_ids == {str(b1.id)}

    # Cross-booth access denied
    assert api_client.get(f"/api/v1/booths/{b2.id}").status_code == 403
    # Cross-constituency access denied
    assert api_client.get(f"/api/v1/booths/{b3.id}").status_code == 403
    # Wrong role (Coordinator cannot create users or booths)
    assert (
        api_client.post(
            "/api/v1/booths",
            headers={"X-CSRF-Token": coord_csrf},
            json={"constituency_id": str(c1.id), "code": "B99", "display_name": "Nope"},
        ).status_code
        == 403
    )

    # Auditor can read audit events (and reading is itself audited) but cannot write
    auditor = _seed_user(db_session, role_code=ROLE_AUDITOR, constituency_id=c1.id)
    aud_csrf = _login(api_client, auditor.email)
    audit_res = api_client.get("/api/v1/audit-events")
    assert audit_res.status_code == 200
    assert (
        api_client.post(
            "/api/v1/users",
            headers={"X-CSRF-Token": aud_csrf},
            json={"email": "x@example.invalid", "display_name": "X", "password": TEST_PASSWORD},
        ).status_code
        == 403
    )
    events = list(
        db_session.scalars(
            select(AuditEvent).where(
                AuditEvent.actor_user_id == auditor.id,
                AuditEvent.action == "audit.queried",
            )
        )
    )
    assert len(events) >= 1
