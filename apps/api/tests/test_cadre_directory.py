"""Integration tests for Party Cadre Directory (ADMIN, RESEARCHER, and scoped CANDIDATE)."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import (
    ROLE_ADMIN,
    ROLE_AUDITOR,
    ROLE_CANDIDATE,
    ROLE_COORDINATOR,
    ROLE_FIELD_WORKER,
    ROLE_RESEARCHER,
)
from mapu_api.modules.geospatial.models import BoothGeospatialMetadata
from mapu_api.modules.organisation.models import (
    CadreMember,
    User,
    UserGeographicScope,
    UserRole,
)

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
    # Geospatial endpoints require an explicit constituency scope, including for admins.
    db_session.add(
        UserGeographicScope(
            user_id=admin.id,
            constituency_id=UUID(c["id"]),
        )
    )
    db_session.commit()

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
    db_session.add(
        BoothGeospatialMetadata(
            booth_id=UUID(b["id"]),
            geometry_type="Point",
            srid=4326,
            longitude=73.7788,
            latitude=15.6716,
            geometry_json={"type": "Point", "coordinates": [73.7788, 15.6716]},
            verification_status="verified",
            within_constituency_boundary=True,
        )
    )

    # Cadre in a separate constituency to verify non-admin scope filtering.
    other_c = api_client.post(
        "/api/v1/constituencies",
        headers={"X-CSRF-Token": csrf},
        json={"code": f"AC-OUT-{uuid4().hex[:4].upper()}", "name": "Outside Cadre Test"},
    ).json()
    other_b = api_client.post(
        "/api/v1/booths",
        headers={"X-CSRF-Token": csrf},
        json={
            "constituency_id": other_c["id"],
            "code": "AC01-OUT-01",
            "display_name": "Outside Scope Booth",
        },
    ).json()
    outside_cm = CadreMember(
        constituency_id=UUID(other_c["id"]),
        booth_id=UUID(other_b["id"]),
        booth_number=99,
        serial_number=1,
        full_name="Outside Scope Cadre",
        village="Outside",
        phone_number="9000000000",
        source_reference="OUTSIDE.pdf",
    )
    db_session.add(outside_cm)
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

    # ADMIN geospatial cadre layer: aggregated by mapped booth with verified coordinate
    geo_res = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/cadres")
    assert geo_res.status_code == 200, geo_res.text
    geo_body = geo_res.json()
    assert geo_body["total_cadres"] == 1
    assert geo_body["booths_with_cadres"] == 1
    assert geo_body["mapped_booths"] == 1
    assert geo_body["unmapped_booths"] == 0
    assert geo_body["booths"][0]["booth_code"] == "AC01-037"
    assert geo_body["booths"][0]["longitude"] == 73.7788
    assert geo_body["booths"][0]["latitude"] == 15.6716
    assert geo_body["booths"][0]["cadre_count"] == 1
    assert geo_body["booths"][0]["cadres"][0]["full_name"] == "Ankush Naik"
    assert "Outside Scope Cadre" not in geo_res.text

    admin_layers = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/layers")
    assert admin_layers.status_code == 200
    assert "cadre_locations" in {layer["layer_id"] for layer in admin_layers.json()["layers"]}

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
    cand_email = _make_user(ROLE_CANDIDATE)

    api_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})

    # RESEARCHER is allowed
    api_client.post("/api/v1/auth/login", json={"email": res_email, "password": TEST_PASSWORD})
    r_csrf = api_client.cookies.get("mapu_csrf")
    r_res = api_client.get(f"/api/v1/cadres?booth_id={b['id']}")
    assert r_res.status_code == 200
    assert r_res.json()["total"] == 1
    r_geo = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/cadres")
    assert r_geo.status_code == 200
    assert r_geo.json()["total_cadres"] == 1
    r_layers = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/layers")
    assert r_layers.status_code == 200
    assert "cadre_locations" in {layer["layer_id"] for layer in r_layers.json()["layers"]}
    api_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": r_csrf})

    # CANDIDATE is allowed, scoped to authorised constituency booths only.
    api_client.post("/api/v1/auth/login", json={"email": cand_email, "password": TEST_PASSWORD})
    c_csrf = api_client.cookies.get("mapu_csrf")
    cand_res = api_client.get("/api/v1/cadres")
    assert cand_res.status_code == 200, cand_res.text
    cand_body = cand_res.json()
    assert cand_body["total"] == 1
    assert cand_body["items"][0]["full_name"] == "Ankush Naik"
    cand_outside = api_client.get(f"/api/v1/cadres?booth_id={other_b['id']}")
    assert cand_outside.status_code == 200
    assert cand_outside.json()["total"] == 0
    cand_csv = api_client.get("/api/v1/cadres/export.csv")
    assert cand_csv.status_code == 200
    assert "Ankush Naik" in cand_csv.text
    assert "Outside Scope Cadre" not in cand_csv.text
    cand_geo = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/cadres")
    assert cand_geo.status_code == 200, cand_geo.text
    cand_geo_body = cand_geo.json()
    assert cand_geo_body["total_cadres"] == 1
    assert cand_geo_body["booths"][0]["cadres"][0]["full_name"] == "Ankush Naik"
    assert "Outside Scope Cadre" not in cand_geo.text
    cand_outside_geo = api_client.get(f"/api/v1/geospatial/constituencies/{other_c['id']}/cadres")
    assert cand_outside_geo.status_code == 403
    cand_layers = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/layers")
    assert cand_layers.status_code == 200
    assert "cadre_locations" in {layer["layer_id"] for layer in cand_layers.json()["layers"]}
    api_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": c_csrf})

    # FIELD_WORKER, COORDINATOR, AUDITOR must be strictly denied (403). Cadre geospatial
    # endpoints deny COORDINATOR/AUDITOR with CADRE_ACCESS_DENIED and omit the cadre layer.
    for denied_email in (fw_email, coord_email, aud_email):
        api_client.post(
            "/api/v1/auth/login", json={"email": denied_email, "password": TEST_PASSWORD}
        )
        d_csrf = api_client.cookies.get("mapu_csrf")
        assert api_client.get("/api/v1/cadres").status_code == 403
        assert api_client.get("/api/v1/cadres/export.csv").status_code == 403
        denied_geo = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/cadres")
        assert denied_geo.status_code == 403
        if denied_email in (coord_email, aud_email):
            assert denied_geo.json()["code"] == "CADRE_ACCESS_DENIED"
            denied_layers = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/layers")
            assert denied_layers.status_code == 200
            assert "cadre_locations" not in {
                layer["layer_id"] for layer in denied_layers.json()["layers"]
            }
        api_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": d_csrf})
