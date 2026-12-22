import os
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.core.security import hash_password
from mapu_api.main import MAX_REQUEST_BODY_BYTES, app
from mapu_api.modules.access_control.policy import ROLE_ADMIN, ROLE_FIELD_WORKER
from mapu_api.modules.gappa.budget import get_monthly_budget_summary, reserve_budget
from mapu_api.modules.gappa.config import GappaSettings
from mapu_api.modules.gappa.models import AiMonthlyUsage
from mapu_api.modules.organisation.models import (
    AuditEvent,
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)

TEST_PASSWORD = "Synthetic!Password#2026"


def test_security_headers_and_request_size_limit() -> None:
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.headers["x-content-type-options"] == "nosniff"
        assert res.headers["x-frame-options"] == "DENY"
        assert res.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        assert "default-src 'none'" in res.headers["content-security-policy"]
        assert res.headers["x-request-id"]
        assert float(res.headers["x-process-time-ms"]) >= 0.0

        # Request with Content-Length > 1 MiB rejected with 413
        oversized = client.post(
            "/api/v1/auth/login",
            content=b"{}",
            headers={"Content-Length": str(MAX_REQUEST_BODY_BYTES + 1)},
        )
        assert oversized.status_code == 413
        assert oversized.json()["code"] == "PAYLOAD_TOO_LARGE"


@pytest.mark.integration
def test_deactivation_immediately_revokes_active_session_and_gappa_daily_rate_limit(
    api_client: TestClient, db_session: Session
) -> None:
    c1 = Constituency(code=f"HRD-{uuid4().hex[:5]}", name="Hardening Area", status="active")
    db_session.add(c1)
    db_session.flush()
    b1 = Booth(constituency_id=c1.id, code="B01", display_name="Hardening Booth", status="active")
    db_session.add(b1)
    db_session.flush()

    admin = User(
        email=f"hrd-admin-{uuid4()}@example.invalid",
        display_name="Hardening Admin",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    worker = User(
        email=f"hrd-fw-{uuid4()}@example.invalid",
        display_name="Hardening Worker",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    db_session.add_all([admin, worker])
    db_session.flush()
    db_session.add_all(
        [
            UserRole(user_id=admin.id, role_code=ROLE_ADMIN),
            UserRole(user_id=worker.id, role_code=ROLE_FIELD_WORKER),
            UserGeographicScope(user_id=admin.id, constituency_id=c1.id, booth_id=b1.id),
            UserGeographicScope(user_id=worker.id, constituency_id=c1.id, booth_id=b1.id),
        ]
    )
    db_session.commit()

    # Worker logs in and gets a valid session cookie
    w_login = api_client.post(
        "/api/v1/auth/login", json={"email": worker.email, "password": TEST_PASSWORD}
    )
    assert w_login.status_code == 200
    worker_session_cookie = api_client.cookies.get("mapu_session")
    assert worker_session_cookie

    # Admin logs in and deactivates worker
    a_login = api_client.post(
        "/api/v1/auth/login", json={"email": admin.email, "password": TEST_PASSWORD}
    )
    assert a_login.status_code == 200
    admin_csrf = api_client.cookies.get("mapu_csrf")
    assert admin_csrf
    deact = api_client.post(
        f"/api/v1/users/{worker.id}/deactivate",
        headers={"X-CSRF-Token": admin_csrf},
    )
    assert deact.status_code == 200

    # Worker's previously valid session cookie is immediately rejected
    api_client.cookies.clear()
    api_client.cookies.set("mapu_session", worker_session_cookie)
    assert api_client.get("/api/v1/auth/session").status_code == 401

    # Re-login as admin and verify GAPPA per-user daily rate limit (30/day)
    api_client.cookies.clear()
    a_login2 = api_client.post(
        "/api/v1/auth/login", json={"email": admin.email, "password": TEST_PASSWORD}
    )
    assert a_login2.status_code == 200
    admin_csrf2 = api_client.cookies.get("mapu_csrf")
    assert admin_csrf2
    assert api_client.get("/api/v1/auth/session").headers["cache-control"] == "no-store"

    # Seed 30 prior gappa.chat audit events for today to hit the daily limit deterministically
    for _ in range(30):
        db_session.add(
            AuditEvent(
                actor_user_id=admin.id,
                action="gappa.chat",
                target_type="scope",
                outcome="success",
            )
        )
    db_session.commit()

    limited = api_client.post(
        "/api/v1/gappa/chat",
        headers={"X-CSRF-Token": admin_csrf2},
        json={"message": "Overview", "language": "en"},
    )
    assert limited.status_code == 429
    assert limited.json()["code"] == "GAPPA_RATE_LIMITED"


@pytest.mark.integration
def test_concurrent_budget_reservations_cannot_overspend_hard_limit() -> None:
    """Verify SELECT FOR UPDATE prevents race-condition overspend across real PostgreSQL sessions."""
    url = os.environ.get("MAPU_DATABASE_URL")
    if not url:
        pytest.skip("MAPU_DATABASE_URL is not configured")

    engine = create_engine(url, pool_pre_ping=True, pool_size=10, max_overflow=5)
    month = f"2098-{uuid4().int % 12 + 1:02d}"
    cfg = GappaSettings(
        gappa_monthly_limit_inr=Decimal("420.00"),
        gappa_soft_alert_inr=Decimal("350.00"),
    )

    # Pre-seed the ledger row so concurrent threads contend on the row lock
    with Session(engine) as init_sess:
        init_sess.add(
            AiMonthlyUsage(
                month=month,
                provider="sarvam_token_factory",
                model="glm5.3-flash",
            )
        )
        init_sess.commit()

    def _try_reserve(_idx: int) -> bool:
        with Session(engine) as sess:
            try:
                reserve_budget(
                    sess,
                    provider="sarvam_token_factory",
                    model="glm5.3-flash",
                    max_cost_inr=Decimal("100.00"),
                    month=month,
                    cfg=cfg,
                )
                sess.commit()
                return True
            except AppError as exc:
                sess.rollback()
                assert exc.status_code == 429
                return False

    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(_try_reserve, range(8)))

        # Under ₹420 limit with ₹100 reservations, exactly 4 succeed and 4 are rejected
        assert sum(outcomes) == 4
        with Session(engine) as check_sess:
            summary = get_monthly_budget_summary(check_sess, month=month, cfg=cfg)
            assert summary.total_committed_inr == Decimal("400.000000")
            assert summary.total_committed_inr <= cfg.gappa_monthly_limit_inr
    finally:
        with Session(engine) as clean_sess:
            clean_sess.execute(delete(AiMonthlyUsage).where(AiMonthlyUsage.month == month))
            clean_sess.commit()
        engine.dispose()


@pytest.mark.integration
def test_bounded_synthetic_latency_benchmark(api_client: TestClient, db_session: Session) -> None:
    """Measure bounded synthetic latency across Intelligence, Reports XLSX, and GAPPA."""
    c1 = Constituency(code=f"PRF-{uuid4().hex[:5]}", name="Perf Area", status="active")
    db_session.add(c1)
    db_session.flush()
    b1 = Booth(constituency_id=c1.id, code="B01", display_name="Perf Booth", status="active")
    db_session.add(b1)
    db_session.flush()
    admin = User(
        email=f"prf-admin-{uuid4()}@example.invalid",
        display_name="Perf Admin",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    db_session.add(admin)
    db_session.flush()
    db_session.add_all(
        [
            UserRole(user_id=admin.id, role_code=ROLE_ADMIN),
            UserGeographicScope(user_id=admin.id, constituency_id=c1.id, booth_id=b1.id),
        ]
    )
    db_session.commit()

    res = api_client.post(
        "/api/v1/auth/login", json={"email": admin.email, "password": TEST_PASSWORD}
    )
    assert res.status_code == 200
    csrf = api_client.cookies.get("mapu_csrf")
    assert csrf

    latencies_ms: list[float] = []
    for _ in range(5):
        t0 = time.perf_counter()
        assert (
            api_client.get(
                "/api/v1/intelligence/overview", params={"constituency_id": str(c1.id)}
            ).status_code
            == 200
        )
        assert (
            api_client.post(
                "/api/v1/reports/export.xlsx",
                headers={"X-CSRF-Token": csrf},
                json={"constituency_id": str(c1.id)},
            ).status_code
            == 200
        )
        assert (
            api_client.post(
                "/api/v1/gappa/chat",
                headers={"X-CSRF-Token": csrf},
                json={"message": "Give operational overview", "language": "en"},
            ).status_code
            == 200
        )
        latencies_ms.append((time.perf_counter() - t0) * 1000)

    # Combined 3-call synthetic chain completes well under 2 seconds per iteration locally
    assert max(latencies_ms) < 2000.0
