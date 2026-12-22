"""Unit & integration tests for voter name / short booth address formatting and elector check-in."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import ROLE_ADMIN, ROLE_FIELD_WORKER
from mapu_api.modules.assignments.formatting import (
    format_short_booth_address,
    format_short_elector_address,
    format_voter_name,
)
from mapu_api.modules.assignments.models import BoothElector
from mapu_api.modules.organisation.models import User, UserRole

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
