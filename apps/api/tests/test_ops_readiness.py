from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from mapu_api.core.config import Settings, settings
from mapu_api.core.preflight import validate_runtime_configuration
from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import ROLE_ADMIN, ROLE_AUDITOR, ROLE_FIELD_WORKER
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)

TEST_PASSWORD = "Synthetic!Password#2026"


@pytest.mark.integration
def test_ready_reports_non_sensitive_dependency_status(api_client: TestClient) -> None:
    response = api_client.get("/api/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["database"] == "ok"
    deps = body["dependencies"]
    assert deps["database"]["status"] == "ok"
    assert deps["qdrant"]["status"] in {"unconfigured", "ok", "unavailable"}
    assert deps["ai_provider"]["status"] in {"configured", "unconfigured"}
    assert deps["config"]["status"] in {"ok", "degraded"}
    serialized = str(body).lower()
    assert "postgresql" not in serialized
    assert "password" not in serialized
    assert "api_key" not in serialized


@pytest.mark.integration
def test_ops_metrics_requires_admin_or_auditor(api_client: TestClient, db_session: Session) -> None:
    c1 = Constituency(code=f"OPS-{uuid4().hex[:5]}", name="Ops Area", status="active")
    db_session.add(c1)
    db_session.flush()
    b1 = Booth(constituency_id=c1.id, code="B01", display_name="Ops Booth", status="active")
    db_session.add(b1)
    db_session.flush()

    admin = User(
        email=f"ops-admin-{uuid4()}@example.invalid",
        display_name="Ops Admin",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    auditor = User(
        email=f"ops-auditor-{uuid4()}@example.invalid",
        display_name="Ops Auditor",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    worker = User(
        email=f"ops-fw-{uuid4()}@example.invalid",
        display_name="Ops Worker",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    db_session.add_all([admin, auditor, worker])
    db_session.flush()
    db_session.add_all(
        [
            UserRole(user_id=admin.id, role_code=ROLE_ADMIN),
            UserRole(user_id=auditor.id, role_code=ROLE_AUDITOR),
            UserRole(user_id=worker.id, role_code=ROLE_FIELD_WORKER),
            UserGeographicScope(user_id=admin.id, constituency_id=c1.id, booth_id=b1.id),
            UserGeographicScope(user_id=auditor.id, constituency_id=c1.id, booth_id=b1.id),
            UserGeographicScope(user_id=worker.id, constituency_id=c1.id, booth_id=b1.id),
        ]
    )
    db_session.commit()

    # Unauthenticated -> 401
    api_client.cookies.clear()
    assert api_client.get("/api/v1/ops/metrics").status_code == 401

    # Field worker -> 403
    api_client.cookies.clear()
    assert (
        api_client.post(
            "/api/v1/auth/login", json={"email": worker.email, "password": TEST_PASSWORD}
        ).status_code
        == 200
    )
    assert api_client.get("/api/v1/ops/metrics").status_code == 403

    # Auditor -> 200
    api_client.cookies.clear()
    assert (
        api_client.post(
            "/api/v1/auth/login", json={"email": auditor.email, "password": TEST_PASSWORD}
        ).status_code
        == 200
    )
    auditor_resp = api_client.get("/api/v1/ops/metrics")
    assert auditor_resp.status_code == 200
    payload = auditor_resp.json()
    assert "http" in payload["metrics"]
    assert "gappa" in payload["metrics"]
    assert "xlsx_export" in payload["metrics"]
    assert "database_pool" in payload
    assert "gappa_budget" in payload
    assert payload["gappa_budget"]["limit_inr"] > 0

    # Admin -> 200
    api_client.cookies.clear()
    assert (
        api_client.post(
            "/api/v1/auth/login", json={"email": admin.email, "password": TEST_PASSWORD}
        ).status_code
        == 200
    )
    assert api_client.get("/api/v1/ops/metrics").status_code == 200


def test_report_export_concurrency_setting_defaults_and_validation(monkeypatch) -> None:
    monkeypatch.delenv("MAPU_REPORT_EXPORT_MAX_CONCURRENT", raising=False)
    assert Settings(_env_file=None).report_export_max_concurrent == 4
    assert (
        Settings(_env_file=None, report_export_max_concurrent=1).report_export_max_concurrent == 1
    )
    with pytest.raises(ValidationError):
        Settings(_env_file=None, report_export_max_concurrent=0)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, report_export_max_concurrent=-1)

    monkeypatch.setenv("MAPU_REPORT_EXPORT_MAX_CONCURRENT", "1")
    assert Settings(_env_file=None).report_export_max_concurrent == 1
    monkeypatch.setenv("MAPU_REPORT_EXPORT_MAX_CONCURRENT", "0")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_preflight_validates_non_dev_configuration(monkeypatch) -> None:
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "database_url", "postgresql+psycopg://u:p@postgres:5432/mapu")
    monkeypatch.setattr(settings, "mfa_encryption_key", None)
    monkeypatch.setattr(settings, "cookie_secure", False)
    monkeypatch.setattr(settings, "cors_origin", "*")

    errors = validate_runtime_configuration()
    assert any("MAPU_MFA_ENCRYPTION_KEY" in e for e in errors)
    assert any("MAPU_COOKIE_SECURE" in e for e in errors)
    assert any("MAPU_CORS_ORIGIN" in e for e in errors)

    monkeypatch.setattr(settings, "environment", "staging")
    monkeypatch.setattr(settings, "mfa_encryption_key", Fernet.generate_key().decode("ascii"))
    monkeypatch.setattr(settings, "cookie_secure", True)
    monkeypatch.setattr(settings, "cors_origin", "https://mapu.internal.example.org")
    assert validate_runtime_configuration() == []
