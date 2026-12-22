"""Unit and PostgreSQL integration tests for the Geospatial Intelligence Engine."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import (
    ROLE_ADMIN,
    ROLE_FIELD_WORKER,
    ROLE_RESEARCHER,
)
from mapu_api.modules.geospatial.geometry import (
    detect_duplicate_coordinate_groups,
    point_in_geojson_geometry,
    validate_geojson_polygon,
)
from mapu_api.modules.geospatial.models import ConstituencyGeospatialMetadata
from mapu_api.modules.organisation.models import (
    AuditEvent,
    User,
    UserGeographicScope,
    UserRole,
)

TEST_PASSWORD = "Synthetic!Password#2026"

SAMPLE_POLYGON = {
    "type": "Polygon",
    "coordinates": [
        [
            [73.68, 15.63],
            [73.82, 15.63],
            [73.82, 15.73],
            [73.68, 15.73],
            [73.68, 15.63],
        ]
    ],
}


def test_geometry_validation_point_in_polygon_and_duplicates_unit() -> None:
    valid, issues, bbox = validate_geojson_polygon(SAMPLE_POLYGON)
    assert valid is True
    assert issues == []
    assert bbox == [73.68, 15.63, 73.82, 15.73]

    # Inside vs outside boundary
    assert point_in_geojson_geometry(73.73, 15.67, SAMPLE_POLYGON) is True
    assert point_in_geojson_geometry(74.10, 15.40, SAMPLE_POLYGON) is False

    # Unclosed ring fails validation
    bad_poly = {
        "type": "Polygon",
        "coordinates": [[[73.68, 15.63], [73.82, 15.63], [73.82, 15.73], [73.68, 15.73]]],
    }
    ok_bad, bad_issues, _ = validate_geojson_polygon(bad_poly)
    assert ok_bad is False
    assert any("not closed" in i for i in bad_issues)

    # Duplicate coordinate grouping
    dups = detect_duplicate_coordinate_groups(
        [
            ("AC01-002", 73.712345, 15.681234),
            ("AC01-003", 73.712345, 15.681234),
            ("AC01-004", 73.740001, 15.660001),
        ]
    )
    assert len(dups) == 1
    assert dups[0]["booth_codes"] == ["AC01-002", "AC01-003"]


@pytest.mark.integration
def test_geospatial_apis_verification_workflow_rbac_and_audit(
    api_client: TestClient, db_session: Session
) -> None:
    admin = User(
        email=f"syn-geo-admin-{uuid4().hex[:8]}@example.invalid",
        display_name="Synthetic Geo Admin",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    researcher = User(
        email=f"syn-geo-res-{uuid4().hex[:8]}@example.invalid",
        display_name="Synthetic Geo Researcher",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    field_worker = User(
        email=f"syn-geo-fw-{uuid4().hex[:8]}@example.invalid",
        display_name="Synthetic Geo Field Worker",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    db_session.add_all([admin, researcher, field_worker])
    db_session.flush()
    db_session.add_all(
        [
            UserRole(user_id=admin.id, role_code=ROLE_ADMIN),
            UserRole(user_id=researcher.id, role_code=ROLE_RESEARCHER),
            UserRole(user_id=field_worker.id, role_code=ROLE_FIELD_WORKER),
        ]
    )
    db_session.commit()

    def _login(email: str) -> str:
        r = api_client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
        assert r.status_code == 200, r.text
        csrf = api_client.cookies.get("mapu_csrf")
        assert csrf
        return csrf

    admin_csrf = _login(admin.email)
    c = api_client.post(
        "/api/v1/constituencies",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "code": f"AC-GEO-{uuid4().hex[:4].upper()}",
            "name": "Mandrem Geo Test",
            "source_reference": "CEO Goa Draft Roll 2027",
        },
    ).json()
    b1 = api_client.post(
        "/api/v1/booths",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "constituency_id": c["id"],
            "code": "AC01-002",
            "display_name": "Government Primary School, Talwada, Querim (East Wing)",
            "source_reference": "CEO Goa Draft Roll 2027",
        },
    ).json()
    b2 = api_client.post(
        "/api/v1/booths",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "constituency_id": c["id"],
            "code": "AC01-003",
            "display_name": "Government Primary School, Talwada, Querim (West Wing)",
            "source_reference": "CEO Goa Draft Roll 2027",
        },
    ).json()
    b3 = api_client.post(
        "/api/v1/booths",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "constituency_id": c["id"],
            "code": "AC01-004",
            "display_name": "Government Primary School, Madhalawada, Querim (East Wing)",
            "source_reference": "CEO Goa Draft Roll 2027",
        },
    ).json()

    # Grant scopes to admin, researcher & field worker and insert provisional boundary
    db_session.add_all(
        [
            UserGeographicScope(user_id=admin.id, constituency_id=UUID(c["id"])),
            UserGeographicScope(user_id=researcher.id, constituency_id=UUID(c["id"])),
            UserGeographicScope(
                user_id=field_worker.id, constituency_id=UUID(c["id"]), booth_id=UUID(b1["id"])
            ),
            ConstituencyGeospatialMetadata(
                constituency_id=UUID(c["id"]),
                feature_id="IN-GA-AC-1-TEST",
                geometry_type="Polygon",
                srid=4326,
                geometry_json=SAMPLE_POLYGON,
                bbox_min_lon=73.68,
                bbox_min_lat=15.63,
                bbox_max_lon=73.82,
                bbox_max_lat=15.73,
                verification_status="provisional",
                geometry_source="DataMeet India Maps (provisional test)",
                source_reference="test-sha256",
                source_license="CC-BY-SA-2.5-IN",
            ),
        ]
    )
    db_session.commit()

    # 1. Geometry endpoint returns valid polygon, bbox, and provisional provenance
    geom_res = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/geometry")
    assert geom_res.status_code == 200, geom_res.text
    gdata = geom_res.json()
    assert gdata["geometry_valid"] is True
    assert gdata["bbox"] == [73.68, 15.63, 73.82, 15.73]
    assert gdata["verification_status"] == "provisional"
    assert gdata["srid"] == 4326

    # 2. Booths start unavailable with geometry=None (zero fabricated coordinates)
    booths_res = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/booths")
    assert booths_res.status_code == 200
    bdata = booths_res.json()
    assert bdata["total_booths"] == 3
    assert bdata["verified_count"] == 0
    assert bdata["unavailable_count"] == 3
    assert all(item["geometry"] is None for item in bdata["booths"])

    # 3. Operational endpoint never invents 0/0 percentages and exposes zero personal voter records
    op_res = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/operational")
    assert op_res.status_code == 200
    op_data = op_res.json()
    assert op_data["total_booths"] == 3
    assert op_data["visit_1_completion_pct"] is None
    assert op_data["visit_2_completion_pct"] is None
    assert all(b["operational_state"] == "no_operational_data" for b in op_data["booths"])
    assert "elector_name" not in op_res.text

    # 4. Layers endpoint marks booth pin layers unavailable while 0 verified pins exist
    layers_res = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/layers")
    assert layers_res.status_code == 200
    layer_by_id = {x["layer_id"]: x for x in layers_res.json()["layers"]}
    assert layer_by_id["constituency_boundary"]["available"] is True
    assert layer_by_id["polling_station_markers"]["available"] is False

    # 5. Admin submits candidate coordinate for b1 -> remains unverified (geometry=None)
    cand_res = api_client.post(
        f"/api/v1/geospatial/booths/{b1['id']}/candidate",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "longitude": 73.712345,
            "latitude": 15.681234,
            "coordinate_source": "CEO Goa Nazri Naksha Field Capture",
            "source_reference": "https://ceo.goa.gov.in/polling-station-voter-count/#part-2",
            "review_notes": "Submitted from synthetic test fixture.",
        },
    )
    assert cand_res.status_code == 200, cand_res.text
    cand = cand_res.json()
    assert cand["coordinate_status"] == "candidate"
    assert cand["geometry"] is None
    assert cand["candidate"]["within_constituency_boundary"] is True

    # 6. Admin verifies b1 candidate -> geometry Point created + audit logged
    ver_res = api_client.post(
        f"/api/v1/geospatial/booths/{b1['id']}/verify",
        headers={"X-CSRF-Token": admin_csrf},
        json={"review_notes": "Verified against official polling station description."},
    )
    assert ver_res.status_code == 200, ver_res.text
    ver = ver_res.json()
    assert ver["coordinate_status"] == "verified"
    assert ver["geometry"] == {"type": "Point", "coordinates": [73.712345, 15.681234]}
    assert ver["within_constituency_boundary"] is True
    assert ver["verified_by_name"] == "Synthetic Geo Admin"
    assert ver["verified_at"] is not None

    # Verify b2 at same shared-building coordinate -> triggers duplicate coordinate audit group
    assert (
        api_client.post(
            f"/api/v1/geospatial/booths/{b2['id']}/verify",
            headers={"X-CSRF-Token": admin_csrf},
            json={
                "longitude": 73.712345,
                "latitude": 15.681234,
                "coordinate_source": "CEO Goa Nazri Naksha (Shared Wing)",
                "source_reference": "https://ceo.goa.gov.in/polling-station-voter-count/#part-3",
            },
        ).status_code
        == 200
    )

    # Verify b3 outside boundary -> flagged in outside_boundary_booths
    assert (
        api_client.post(
            f"/api/v1/geospatial/booths/{b3['id']}/verify",
            headers={"X-CSRF-Token": admin_csrf},
            json={
                "longitude": 74.100000,
                "latitude": 15.400000,
                "coordinate_source": "Erroneous Coordinate Check",
                "source_reference": "ref://outside-check",
            },
        ).status_code
        == 200
    )

    qual_res = api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/quality")
    assert qual_res.status_code == 200
    qdata = qual_res.json()
    assert qdata["verified_coordinates"] == 3
    assert qdata["coordinate_completeness_pct"] == 100.0
    assert len(qdata["duplicate_coordinate_groups"]) == 1
    assert qdata["duplicate_coordinate_groups"][0]["booth_codes"] == ["AC01-002", "AC01-003"]
    assert qdata["outside_boundary_booths"] == ["AC01-004"]

    # Reject b3 -> clears geometry back to None
    rej_res = api_client.post(
        f"/api/v1/geospatial/booths/{b3['id']}/reject",
        headers={"X-CSRF-Token": admin_csrf},
        json={"review_notes": "Outside constituency polygon.", "reset_to_unavailable": False},
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["coordinate_status"] == "rejected"
    assert rej_res.json()["geometry"] is None

    # Confirm audit events recorded
    actions = set(
        db_session.scalars(
            select(AuditEvent.action).where(
                AuditEvent.target_id.in_([UUID(b1["id"]), UUID(b2["id"]), UUID(b3["id"])])
            )
        )
    )
    assert "geospatial.booth_coordinate_candidate_submitted" in actions
    assert "geospatial.booth_coordinate_verified" in actions
    assert "geospatial.booth_coordinate_rejected" in actions

    # 7. RBAC: Researcher can read geospatial endpoints but is denied verification mutations (403)
    res_csrf = _login(researcher.email)
    assert api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/booths").status_code == 200
    assert (
        api_client.post(
            f"/api/v1/geospatial/booths/{b1['id']}/verify",
            headers={"X-CSRF-Token": res_csrf},
            json={"review_notes": "Unauthorized attempt"},
        ).status_code
        == 403
    )

    # 8. RBAC: Field Worker is denied geospatial read and write endpoints (403)
    fw_csrf = _login(field_worker.email)
    assert (
        api_client.get(f"/api/v1/geospatial/constituencies/{c['id']}/geometry").status_code == 403
    )
    assert (
        api_client.post(
            f"/api/v1/geospatial/booths/{b1['id']}/candidate",
            headers={"X-CSRF-Token": fw_csrf},
            json={
                "longitude": 73.71,
                "latitude": 15.68,
                "coordinate_source": "Field attempt",
                "source_reference": "ref://fw",
            },
        ).status_code
        == 403
    )
