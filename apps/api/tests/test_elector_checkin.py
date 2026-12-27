"""Unit & integration tests for voter name / short booth address formatting and elector check-in."""

from datetime import UTC, datetime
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
from mapu_api.modules.assignments.formatting import (
    format_short_booth_address,
    format_short_elector_address,
    format_voter_name,
)
from mapu_api.modules.assignments.models import Assignment, BoothElector, HouseholdReference
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)
from mapu_api.modules.questionnaires.models import SurveyVersion

TEST_PASSWORD = "Synthetic!Password#2026"


def test_formatting_helpers_normalize_and_handle_edge_cases() -> None:
    assert format_voter_name("  SEBASTIAO   XAVIER FERNANDES ") == "Sebastiao Xavier Fernandes"
    assert format_voter_name("ANARUZARIA D'SOUZA") == "Anaruzaria D'Souza"
    assert format_voter_name("Sebastiao Xavier Fernandes") == "Sebastiao Xavier Fernandes"
    assert format_voter_name("   ") is None
    assert format_voter_name(None) is None

    assert (
        format_short_booth_address("AC01-001", "Government Primary School, Tiracol")
        == "AC01-001 · Govt Primary School, Tiracol"
    )
    assert (
        format_short_booth_address(
            "AC01-002",
            "Government Primary School, Talwada, Querim (East Wing), North Goa 403524",
        )
        == "AC01-002 · Govt Primary School, Talwada"
    )
    assert format_short_booth_address("12", None) == "Booth #12"
    assert format_short_booth_address("AC01-009", "") == "AC01-009"
    assert format_short_booth_address(None, None) == "N/A"

    assert (
        format_short_elector_address("3", "Near Church, Tiracol 403524", None)
        == "H.No. 3, Near Church, Tiracol"
    )
    assert format_short_elector_address("H NO.100", "Near Hill Rock", None) == (
        "H NO.100, Near Hill Rock"
    )
    assert format_short_elector_address(None, None, None) == "N/A"


@pytest.mark.integration
def test_person_linked_elector_checkin_and_short_booth_wiring(
    api_client: TestClient, db_session: Session
) -> None:
    admin = User(
        email=f"syn-elc-admin-{uuid4().hex[:8]}@example.invalid",
        display_name="Synthetic Elector Admin",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    db_session.add(admin)
    db_session.flush()
    db_session.add(UserRole(user_id=admin.id, role_code=ROLE_ADMIN))
    # Keep this test independent of pre-seeded environments by ensuring an active survey.
    db_session.add(
        SurveyVersion(
            code=f"ELC-{uuid4().hex[:6].upper()}",
            version_number=1,
            title="Synthetic Check-In Survey",
            status="published",
            created_by=admin.id,
            published_at=datetime.now(UTC),
        )
    )
    db_session.commit()

    res = api_client.post(
        "/api/v1/auth/login", json={"email": admin.email, "password": TEST_PASSWORD}
    )
    assert res.status_code == 200
    admin_csrf = api_client.cookies.get("mapu_csrf")
    assert admin_csrf

    c = api_client.post(
        "/api/v1/constituencies",
        headers={"X-CSRF-Token": admin_csrf},
        json={"code": f"AC-ELC-{uuid4().hex[:4].upper()}", "name": "Mandrem Check-In Test"},
    ).json()
    b = api_client.post(
        "/api/v1/booths",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "constituency_id": c["id"],
            "code": "AC01-001",
            "display_name": "Government Primary School, Tiracol",
        },
    ).json()

    # Seed two booth electors directly in DB
    booth_uuid = UUID(b["id"])
    e1 = BoothElector(
        booth_id=booth_uuid,
        part_number=1,
        serial_number=1,
        full_name="SEBASTIAO XAVIER FERNANDES",
        relative_name="Xavier Fernandes",
        relative_type="Father",
        house_no="3",
        section_name="Near Church, Tiracol",
        address="H.No. 3, Near Church, Tiracol, 403524",
        age=79,
        gender="Male",
        epic_no="TRW0273011",
        is_synthetic=True,
    )
    e2 = BoothElector(
        booth_id=booth_uuid,
        part_number=1,
        serial_number=2,
        full_name="Julie Sebastiao Fernandes",
        relative_name="Sebastiao Fernandes",
        relative_type="Husband",
        house_no="3",
        section_name="Near Church, Tiracol",
        address="H.No. 3, Near Church, Tiracol, 403524",
        age=67,
        gender="Female",
        epic_no="TRW0226530",
        is_synthetic=True,
    )
    db_session.add_all([e1, e2])
    db_session.commit()

    # Create a scoped FIELD_WORKER
    fw_email = f"syn-elc-fw-{uuid4().hex[:8]}@example.invalid"
    fw = api_client.post(
        "/api/v1/users",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "email": fw_email,
            "display_name": "Synthetic Field Worker",
            "password": TEST_PASSWORD,
            "status": "active",
        },
    ).json()
    api_client.post(
        f"/api/v1/users/{fw['id']}/roles",
        headers={"X-CSRF-Token": admin_csrf},
        json={"role_code": ROLE_FIELD_WORKER},
    )
    api_client.post(
        f"/api/v1/users/{fw['id']}/scopes",
        headers={"X-CSRF-Token": admin_csrf},
        json={"constituency_id": c["id"], "booth_id": b["id"]},
    )

    # Verify Admin booth operations & CSV export show booth_short and total_electors
    b_ops = api_client.get(f"/api/v1/operations/booths?constituency_id={c['id']}").json()
    assert b_ops["items"][0]["booth_short"] == "AC01-001 · Govt Primary School, Tiracol"
    assert b_ops["items"][0]["total_electors"] == 2

    csv_res = api_client.get(f"/api/v1/operations/booths/{b['id']}/export.csv")
    assert csv_res.status_code == 200
    assert "Sebastiao Xavier Fernandes" in csv_res.text

    api_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    # Surveyor lists booth electors, searches by name, marks e2 not_available, starts e1 interview
    api_client.post("/api/v1/auth/login", json={"email": fw_email, "password": TEST_PASSWORD})
    fw_csrf = api_client.cookies.get("mapu_csrf")
    assert fw_csrf

    roster = api_client.get(f"/api/v1/booths/{b['id']}/electors?q=Sebastiao").json()
    assert roster["booth_short"] == "AC01-001 · Govt Primary School, Tiracol"
    assert roster["total_electors"] == 2
    assert roster["items"][0]["full_name"] == "Sebastiao Xavier Fernandes"
    assert roster["items"][0]["short_address"] == "H.No. 3, Near Church, Tiracol"

    na = api_client.patch(
        f"/api/v1/booths/{b['id']}/electors/{e2.id}/availability",
        headers={"X-CSRF-Token": fw_csrf},
        json={"availability_status": "not_available"},
    )
    assert na.status_code == 200, na.text

    started = api_client.post(
        "/api/v1/me/interviews",
        headers={"X-CSRF-Token": fw_csrf},
        json={"booth_id": b["id"], "elector_id": str(e1.id), "is_synthetic": True},
    )
    assert started.status_code == 201, started.text
    asg = started.json()
    assert asg["elector_name"] == "Sebastiao Xavier Fernandes"
    assert asg["booth_short"] == "AC01-001 · Govt Primary School, Tiracol"
    assert asg["short_address"] == "H.No. 3, Near Church, Tiracol"


def _login(client: TestClient, email: str, password: str = TEST_PASSWORD) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def _mk_user(
    db: Session,
    role: str,
    *,
    constituency: Constituency | None = None,
    booth: Booth | None = None,
    prefix: str = "vs",
) -> User:
    user = User(
        email=f"{prefix}-{uuid4().hex[:8]}@example.invalid",
        display_name=f"Synthetic {role} {prefix}",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_code=role))
    if constituency is not None:
        db.add(
            UserGeographicScope(
                user_id=user.id,
                constituency_id=constituency.id,
                booth_id=booth.id if booth is not None else None,
            )
        )
    db.flush()
    return user


def _seed_voter_search_world(db: Session) -> dict:
    constituency = Constituency(
        code=f"VS-{uuid4().hex[:5].upper()}", name="Voter Search Test", status="active"
    )
    other_constituency = Constituency(
        code=f"VS-O-{uuid4().hex[:5].upper()}", name="Other Search Area", status="active"
    )
    db.add_all([constituency, other_constituency])
    db.flush()
    booth = Booth(
        constituency_id=constituency.id,
        code=f"VSA-{uuid4().hex[:4].upper()}",
        display_name="Synthetic Voter Search Booth A",
        status="active",
    )
    other_booth = Booth(
        constituency_id=constituency.id,
        code=f"VSB-{uuid4().hex[:4].upper()}",
        display_name="Synthetic Voter Search Booth B",
        status="active",
    )
    db.add_all([booth, other_booth])
    db.flush()
    admin = _mk_user(db, ROLE_ADMIN, constituency=constituency, booth=booth, prefix="adm")

    e1 = BoothElector(
        booth_id=booth.id,
        part_number=37,
        serial_number=101,
        full_name="SEBASTIAO XAVIER FERNANDES",
        relative_name="Xavier Fernandes",
        relative_type="Father",
        house_no="3",
        section_name="Near Church, Tiracol",
        address="H.No. 3, Near Church, Tiracol, 403524",
        age=79,
        gender="Male",
        epic_no="TRW0273011",
        is_synthetic=True,
    )
    e2 = BoothElector(
        booth_id=booth.id,
        part_number=37,
        serial_number=102,
        full_name="Julie Sebastiao Fernandes",
        relative_name="Sebastiao Fernandes",
        relative_type="Husband",
        house_no="3",
        section_name="Near Church, Tiracol",
        address="H.No. 3, Near Church, Tiracol, 403524",
        age=67,
        gender="Female",
        epic_no="TRW0226530",
        is_synthetic=True,
    )
    e3 = BoothElector(
        booth_id=booth.id,
        part_number=37,
        serial_number=103,
        full_name="ANARUZARIA D'SOUZA",
        relative_name="Antonio D'Souza",
        relative_type="Father",
        house_no="7",
        section_name="Church Road, Tiracol",
        address="House 7, Church Road, Tiracol",
        age=51,
        gender="Female",
        epic_no="TRW0226531",
        is_synthetic=True,
    )
    e4 = BoothElector(
        booth_id=booth.id,
        part_number=38,
        serial_number=104,
        full_name="JOSÉ MARIA D'SOUZA",
        relative_name="Francisco D'Souza",
        relative_type="Husband",
        house_no="9",
        section_name="Panchayat Road",
        address="House 9, Panchayat Road",
        age=44,
        gender="Male",
        epic_no="TRW0226532",
        is_synthetic=True,
    )
    e5 = BoothElector(
        booth_id=booth.id,
        part_number=38,
        serial_number=105,
        full_name="Meghavati Sadanand Palni",
        relative_name="Sadanand Palni",
        relative_type="Father",
        house_no="11",
        section_name="Market Lane",
        address="House 11, Market Lane",
        age=39,
        gender="Female",
        epic_no="XYZ0000105",
        is_synthetic=True,
    )
    e6 = BoothElector(
        booth_id=booth.id,
        part_number=38,
        serial_number=106,
        full_name="Maria-Ana D'Souza",
        relative_name="Jose D'Souza",
        relative_type="Father",
        house_no="13",
        section_name="Church Lane",
        address="House 13, Church Lane",
        age=35,
        gender="Female",
        epic_no="TRW0226533",
        is_synthetic=True,
    )
    other = BoothElector(
        booth_id=other_booth.id,
        part_number=37,
        serial_number=201,
        full_name="Sebastiao Other Booth Voter",
        relative_name="Other Booth Relative",
        relative_type="Father",
        house_no="21",
        section_name="Other Lane",
        address="House 21, Other Lane",
        age=60,
        gender="Male",
        epic_no="OTH0000201",
        is_synthetic=True,
    )
    db.add_all([e1, e2, e3, e4, e5, e6, other])
    db.flush()

    reference = HouseholdReference(
        booth_id=booth.id,
        reference_code=f"HH-VS{uuid4().hex[:5].upper()}",
        status="assigned",
        is_synthetic=True,
        created_by=admin.id,
    )
    db.add(reference)
    db.flush()
    db.add(
        Assignment(
            household_reference_id=reference.id,
            booth_id=booth.id,
            elector_id=e5.id,
            field_worker_id=admin.id,
            assigned_by=admin.id,
            status="assigned",
        )
    )
    db.commit()
    return {
        "constituency": constituency,
        "other_constituency": other_constituency,
        "booth": booth,
        "other_booth": other_booth,
        "admin": admin,
        "e1": e1,
        "e2": e2,
        "e3": e3,
        "e4": e4,
        "e5": e5,
        "e6": e6,
        "other": other,
        "reference": reference,
    }


def _get_electors(client: TestClient, booth: Booth, **params) -> dict:
    res = client.get(f"/api/v1/booths/{booth.id}/electors", params={"limit": 100, **params})
    assert res.status_code == 200, res.text
    return res.json()


@pytest.mark.integration
def test_booth_elector_search_normalization_matching_and_isolation(
    api_client: TestClient, db_session: Session
) -> None:
    world = _seed_voter_search_world(db_session)
    booth = world["booth"]
    other_booth = world["other_booth"]
    e1, e2, e3, e4, e5, e6 = (
        world["e1"],
        world["e2"],
        world["e3"],
        world["e4"],
        world["e5"],
        world["e6"],
    )
    _login(api_client, world["admin"].email)

    def ids_for(query: str, target: Booth = booth) -> set[str]:
        data = _get_electors(api_client, target, q=query)
        return {str(item["elector_id"]) for item in data["items"]}

    # Exact full-name and partial first/surname search.
    assert ids_for("Sebastiao Xavier Fernandes") == {str(e1.id)}
    assert ids_for("Sebas") == {str(e1.id), str(e2.id)}
    assert ids_for("Fernan") == {str(e1.id), str(e2.id)}

    # Case-insensitive search.
    assert ids_for("SEBASTIAO") == {str(e1.id), str(e2.id)}
    assert ids_for("sebastiao") == {str(e1.id), str(e2.id)}

    # Accent-insensitive search (with and without diacritics).
    assert str(e4.id) in ids_for("Jose Maria")
    assert str(e4.id) in ids_for("JOSÉ MARIA")
    assert ids_for("jose") == {str(e4.id), str(e6.id)}

    # Apostrophe, punctuation and hyphen handling.
    assert ids_for("D'Souza") == {str(e3.id), str(e4.id), str(e6.id)}
    assert ids_for("D Souza") == {str(e3.id), str(e4.id), str(e6.id)}
    assert ids_for("DSouza") == {str(e3.id), str(e4.id), str(e6.id)}
    assert ids_for("D\u2019Souza") == {str(e3.id), str(e4.id), str(e6.id)}
    assert ids_for("Maria-Ana") == {str(e6.id)}
    assert ids_for("Maria Ana") == {str(e6.id)}

    # Multiple spaces and initials / multi-word names.
    assert ids_for("  Sebastiao   Fernandes  ") == {str(e1.id), str(e2.id)}
    assert ids_for("S X Fernandes") == {str(e1.id)}

    # Relative-name search.
    assert ids_for("Antonio") == {str(e3.id)}

    # Avoid accidental substring overmatching: "Ana" must not match Sadanand.
    assert ids_for("Ana") == {str(e3.id), str(e6.id)}

    # Preserve serial number, EPIC, address and reference-code searching.
    assert ids_for("105") == {str(e5.id)}
    assert ids_for("TRW0273") == {str(e1.id)}
    assert str(e1.id) in ids_for("Tiracol")
    assert ids_for(world["reference"].reference_code) == {str(e5.id)}

    # Booth isolation.
    assert ids_for("Other", other_booth) == {str(world["other"].id)}
    assert ids_for("Sebastiao Other", booth) == set()
    assert ids_for("Sebastiao", other_booth) == {str(world["other"].id)}


@pytest.mark.integration
def test_booth_elector_search_status_filter_and_pagination(
    api_client: TestClient, db_session: Session
) -> None:
    world = _seed_voter_search_world(db_session)
    booth = world["booth"]
    e1, e2 = world["e1"], world["e2"]
    world["e2"].availability_status = "not_available"
    db_session.flush()
    _login(api_client, world["admin"].email)

    # Status filter combined with search.
    not_available = _get_electors(api_client, booth, q="Sebastiao", status="not_available")
    assert not_available["total"] == 1
    assert [str(i["elector_id"]) for i in not_available["items"]] == [str(e2.id)]
    not_started = _get_electors(api_client, booth, q="Sebastiao", status="not_started")
    assert [str(i["elector_id"]) for i in not_started["items"]] == [str(e1.id)]
    all_statuses = _get_electors(api_client, booth, q="Sebastiao", status="all")
    assert all_statuses["total"] == 2

    # Pagination after search keeps the filtered total and page size/offset behavior.
    page0 = _get_electors(api_client, booth, q="Fernandes", limit=1, offset=0)
    assert page0["total"] == 2
    assert page0["limit"] == 1
    assert page0["offset"] == 0
    assert [i["serial_number"] for i in page0["items"]] == [101]
    page1 = _get_electors(api_client, booth, q="Fernandes", limit=1, offset=1)
    assert page1["total"] == 2
    assert page1["limit"] == 1
    assert page1["offset"] == 1
    assert [i["serial_number"] for i in page1["items"]] == [102]


@pytest.mark.integration
def test_booth_elector_endpoint_role_allowlist(api_client: TestClient, db_session: Session) -> None:
    world = _seed_voter_search_world(db_session)
    constituency = world["constituency"]
    booth = world["booth"]
    other_booth = world["other_booth"]
    admin = world["admin"]
    researcher = _mk_user(
        db_session, ROLE_RESEARCHER, constituency=constituency, booth=booth, prefix="res"
    )
    coordinator = _mk_user(
        db_session, ROLE_COORDINATOR, constituency=constituency, booth=booth, prefix="coord"
    )
    field_worker = _mk_user(
        db_session, ROLE_FIELD_WORKER, constituency=constituency, booth=booth, prefix="fw"
    )
    candidate = _mk_user(
        db_session, ROLE_CANDIDATE, constituency=constituency, booth=booth, prefix="cand"
    )
    auditor = _mk_user(
        db_session, ROLE_AUDITOR, constituency=constituency, booth=booth, prefix="aud"
    )
    db_session.commit()

    # Authorized Admin, Researcher and field-operational roles can read the roster.
    for user in (admin, researcher, coordinator, field_worker):
        _login(api_client, user.email)
        res = api_client.get(
            f"/api/v1/booths/{booth.id}/electors",
            params={"q": "Sebastiao"},
        )
        assert res.status_code == 200, res.text
        assert res.json()["total"] == 2

    # Geospatial map read roles keep existing policy: Field Worker is not a map role.
    for user in (admin, researcher, coordinator, candidate):
        _login(api_client, user.email)
        geo_allowed = api_client.get(
            f"/api/v1/geospatial/booths/{booth.id}/voters", params={"q": "Sebastiao"}
        )
        assert geo_allowed.status_code == 200, geo_allowed.text
        assert geo_allowed.json()["total"] == 2
    _login(api_client, field_worker.email)
    assert (
        api_client.get(
            f"/api/v1/geospatial/booths/{booth.id}/voters", params={"q": "Sebastiao"}
        ).status_code
        == 403
    )

    # Candidate can read the scoped geospatial voter roster but is denied the
    # field-operational elector roster; booth-only scope also rejects sibling booths.
    _login(api_client, candidate.email)
    assert api_client.get(f"/api/v1/booths/{booth.id}/electors").status_code == 403
    assert (
        api_client.get(
            f"/api/v1/geospatial/booths/{other_booth.id}/voters", params={"q": "Sebastiao"}
        ).status_code
        == 403
    )

    # Auditor is explicitly rejected from individual voter identities.
    _login(api_client, auditor.email)
    assert api_client.get(f"/api/v1/booths/{booth.id}/electors").status_code == 403
    assert api_client.get(f"/api/v1/geospatial/booths/{booth.id}/voters").status_code == 403

    # Geospatial voter search also uses the shared normalization.
    _login(api_client, admin.email)
    geo = api_client.get(
        f"/api/v1/geospatial/booths/{booth.id}/voters",
        params={"q": "DSouza"},
    )
    assert geo.status_code == 200, geo.text
    assert {str(i["id"]) for i in geo.json()["items"]} == {
        str(world["e3"].id),
        str(world["e4"].id),
        str(world["e6"].id),
    }
