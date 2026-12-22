"""Integration tests for Party Cadre Directory (strictly ADMIN and RESEARCHER only)."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import (
    ROLE_ADMIN,
    ROLE_AUDITOR,
    ROLE_COORDINATOR,
    ROLE_FIELD_WORKER,
    ROLE_RESEARCHER,
)
from mapu_api.modules.organisation.models import CadreMember, User, UserRole

pytestmark = pytest.mark.integration

TEST_PASSWORD = "Synthetic!Password#2026"


def test_cadre_directory_admin_researcher_only_and_search(
    api_client: TestClient, db_session: Session
) -> None:
    admin = User(
        email=f"syn-cadre-admin-{uuid4().hex[:8]}@example.invalid",
        display_name="Synthetic Cadre Admin",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    db_session.add(admin)
    db_session.flush()
    db_session.add(UserRole(user_id=admin.id, role_code=ROLE_ADMIN))
    db_session.commit()

    assert (
        api_client.post(
            "/api/v1/auth/login", json={"email": admin.email, "password": TEST_PASSWORD}
        ).status_code
        == 200
    )
    csrf = api_client.cookies.get("mapu_csrf")
    assert csrf

    c = api_client.post(
        "/api/v1/constituencies",
        headers={"X-CSRF-Token": csrf},
        json={"code": f"AC-CAD-{uuid4().hex[:4].upper()}", "name": "Mandrem Cadre Test"},
    ).json()
    b = api_client.post(
        "/api/v1/booths",
        headers={"X-CSRF-Token": csrf},
        json={
            "constituency_id": c["id"],
            "code": "AC01-037",
            "display_name": "Government Primary School, Parcem",
        },
    ).json()

    cm = CadreMember(
        constituency_id=UUID(c["id"]),
        booth_id=UUID(b["id"]),
        booth_number=37,
        serial_number=1,
        full_name="Ankush Naik",
        village="Parcem",
        phone_number="9145298525",
        source_reference="PARCEM.pdf",
    )
    db_session.add(cm)
    db_session.commit()

    # ADMIN can read, search, and export CSV
    res = api_client.get(f"/api/v1/cadres?booth_id={b['id']}&q=Ankush")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 1
    assert body["items"][0]["full_name"] == "Ankush Naik"
    assert body["items"][0]["village"] == "Parcem"
    assert body["items"][0]["phone_number"] == "9145298525"
    assert body["items"][0]["booth_short"] == "AC01-037 · Govt Primary School, Parcem"

    csv_res = api_client.get(f"/api/v1/cadres/export.csv?booth_id={b['id']}")
    assert csv_res.status_code == 200
    assert "Ankush Naik" in csv_res.text

    def _make_user(role: str) -> str:
        email = f"syn-cadre-{role.lower()}-{uuid4().hex[:6]}@example.invalid"
        u = api_client.post(
            "/api/v1/users",
            headers={"X-CSRF-Token": csrf},
            json={
                "email": email,
                "display_name": f"Cadre {role}",
                "password": TEST_PASSWORD,
                "status": "active",
            },
        ).json()
        api_client.post(
            f"/api/v1/users/{u['id']}/roles",
            headers={"X-CSRF-Token": csrf},
            json={"role_code": role},
        )
        api_client.post(
            f"/api/v1/users/{u['id']}/scopes",
            headers={"X-CSRF-Token": csrf},
            json={"constituency_id": c["id"]},
        )
        return email

    res_email = _make_user(ROLE_RESEARCHER)
    fw_email = _make_user(ROLE_FIELD_WORKER)
    coord_email = _make_user(ROLE_COORDINATOR)
    aud_email = _make_user(ROLE_AUDITOR)

    api_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})

    # RESEARCHER is allowed
    api_client.post("/api/v1/auth/login", json={"email": res_email, "password": TEST_PASSWORD})
    r_csrf = api_client.cookies.get("mapu_csrf")
    r_res = api_client.get(f"/api/v1/cadres?booth_id={b['id']}")
    assert r_res.status_code == 200
    assert r_res.json()["total"] == 1
    api_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": r_csrf})

    # FIELD_WORKER, COORDINATOR, AUDITOR must be strictly denied (403)
    for denied_email in (fw_email, coord_email, aud_email):
        api_client.post(
            "/api/v1/auth/login", json={"email": denied_email, "password": TEST_PASSWORD}
        )
        d_csrf = api_client.cookies.get("mapu_csrf")
        assert api_client.get("/api/v1/cadres").status_code == 403
        assert api_client.get("/api/v1/cadres/export.csv").status_code == 403
        api_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": d_csrf})
