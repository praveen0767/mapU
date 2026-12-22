"""PostgreSQL integration tests for Admin Booth-Wise Operations Register.

Verifies:
- Constituency -> Booth -> Anonymous Interview tracking
- Server-side search, filtering, sorting, and pagination
- Zero-denominator safe percentages (None, never fabricated)
- Completion state classification (NOT_STARTED, CONSENT_DECLINED, DRAFT, VISIT_2_PENDING, COMPLETED)
- Consent refusal never counted as submitted; drafts never counted as completed
- Booth detail workspace and interview detail audit/answer retrieval with zero PII fields
- RBAC & geographic scope enforcement (ADMIN, COORDINATOR, AUDITOR, FIELD_WORKER)
"""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import (
    ROLE_ADMIN,
    ROLE_AUDITOR,
    ROLE_COORDINATOR,
    ROLE_FIELD_WORKER,
)
from mapu_api.modules.organisation.models import User, UserRole

pytestmark = pytest.mark.integration

TEST_PASSWORD = "Synthetic!Password#2026"
FORBIDDEN_PII_KEYS = {
    "voter_name",
    "epic_number",
    "epic_id",
    "phone",
    "phone_number",
    "mobile",
    "home_address",
    "residential_address",
    "aadhaar",
}


def _create_admin(db: Session) -> User:
    admin = User(
        email=f"syn-booth-ops-admin-{uuid4().hex[:8]}@example.invalid",
        display_name="Synthetic Booth Ops Admin",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    db.add(admin)
    db.flush()
    db.add(UserRole(user_id=admin.id, role_code=ROLE_ADMIN))
    db.commit()
    return admin


def _login(client: TestClient, email: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert res.status_code == 200, res.text
    csrf = client.cookies.get("mapu_csrf")
    assert csrf
    return csrf


def _logout(client: TestClient, csrf: str) -> None:
    res = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert res.status_code == 200


def _create_scoped_user(
    client: TestClient,
    admin_csrf: str,
    *,
    role: str,
    constituency_id: str,
    booth_id: str | None = None,
) -> tuple[str, str]:
    email = f"syn-bops-{role.lower()}-{uuid4().hex[:8]}@example.invalid"
    u = client.post(
        "/api/v1/users",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "email": email,
            "display_name": f"Synthetic {role} User",
            "password": TEST_PASSWORD,
            "status": "active",
        },
    )
    assert u.status_code == 201, u.text
    uid = u.json()["id"]
    assert (
        client.post(
            f"/api/v1/users/{uid}/roles",
            headers={"X-CSRF-Token": admin_csrf},
            json={"role_code": role},
        ).status_code
        == 201
    )
    scope_payload: dict[str, str] = {"constituency_id": constituency_id}
    if booth_id is not None:
        scope_payload["booth_id"] = booth_id
    assert (
        client.post(
            f"/api/v1/users/{uid}/scopes",
            headers={"X-CSRF-Token": admin_csrf},
            json=scope_payload,
        ).status_code
        == 201
    )
    return uid, email


def test_admin_booth_operations_register_e2e(api_client: TestClient, db_session: Session) -> None:
    client = api_client
    admin = _create_admin(db_session)
    admin_csrf = _login(client, admin.email)

    # 1. Create a constituency and 3 verified booths
    c_code = f"AC-01-TEST-{uuid4().hex[:4].upper()}"
    c_res = client.post(
        "/api/v1/constituencies",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "code": c_code,
            "name": "1 - Mandrem Test",
            "source_reference": "https://ceo.goa.gov.in/polling-station-voter-count/ (Draft Roll 2027, sha256:test)",
        },
    )
    assert c_res.status_code == 201, c_res.text
    constituency_id = c_res.json()["id"]

    booths = []
    for idx, label in enumerate(
        [
            "Government Primary School, Tiracol",
            "Government Primary School, Talwada, Querim",
            "Government High School, Mandrem",
        ],
        start=1,
    ):
        b_res = client.post(
            "/api/v1/booths",
            headers={"X-CSRF-Token": admin_csrf},
            json={
                "constituency_id": constituency_id,
                "code": f"AC01-00{idx}",
                "display_name": label,
                "source_reference": "https://ceo.goa.gov.in/polling-station-voter-count/ (Draft Roll 2027, sha256:test)",
            },
        )
        assert b_res.status_code == 201, b_res.text
        booths.append(b_res.json())

    b1_id, b2_id = booths[0]["id"], booths[1]["id"]

    # 2. Verify zero-denominator safety when no interviews exist yet
    reg0 = client.get(f"/api/v1/operations/booths?constituency_id={constituency_id}")
    assert reg0.status_code == 200, reg0.text
    body0 = reg0.json()
    assert body0["overview"]["registered_booths"] == 3
    assert body0["overview"]["assigned_booths"] == 0
    assert body0["overview"]["unassigned_booths"] == 3
    assert body0["overview"]["interviews_started"] == 0
    assert body0["overview"]["visit_1_completion_pct"] is None
    assert body0["overview"]["visit_2_completion_pct"] is None
    assert body0["overview"]["overall_operational_coverage_pct"] == 0.0
    assert body0["total"] == 3
    assert all(row["completion_state"] == "NOT_STARTED" for row in body0["items"])
    assert all(row["metadata_verification"] == "VERIFIED" for row in body0["items"])
    assert all(row["coordinate_availability"] == "UNAVAILABLE" for row in body0["items"])

    # 3. Create published questionnaire + consent version + scoped users
    q_res = client.post(
        "/api/v1/questionnaires",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "code": f"BOOTH-OPS-Q-{uuid4().hex[:6].upper()}",
            "title": "Community Issue Research",
            "description": "Synthetic test survey",
            "questions": [
                {
                    "question_key": "q1_issue",
                    "prompt_text": "Primary local civic issue?",
                    "question_type": "single_choice",
                    "visit_stage": "visit_1",
                    "is_required": True,
                    "display_order": 1,
                    "options": [
                        {
                            "option_code": "water",
                            "option_label": "Drinking water",
                            "display_order": 1,
                        },
                        {"option_code": "roads", "option_label": "Roads", "display_order": 2},
                    ],
                },
                {
                    "question_key": "q2_followup",
                    "prompt_text": "Follow-up confirmation?",
                    "question_type": "yes_no",
                    "visit_stage": "visit_2",
                    "is_required": True,
                    "display_order": 2,
                },
            ],
        },
    )
    assert q_res.status_code == 201, q_res.text
    sv_id = q_res.json()["id"]
    q_list = q_res.json()["questions"]
    q1_id = q_list[0]["id"]
    q1_opt_id = q_list[0]["options"][0]["id"]
    q2_id = q_list[1]["id"]
    assert (
        client.post(
            f"/api/v1/questionnaires/{sv_id}/submit-review",
            headers={"X-CSRF-Token": admin_csrf},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/questionnaires/{sv_id}/publish",
            headers={"X-CSRF-Token": admin_csrf},
        ).status_code
        == 200
    )

    cv_res = client.get("/api/v1/consent/active")
    assert cv_res.status_code == 200, cv_res.text
    cv_id = cv_res.json()["id"]

    _fw_id, fw_email = _create_scoped_user(
        client, admin_csrf, role=ROLE_FIELD_WORKER, constituency_id=constituency_id, booth_id=b1_id
    )
    _, coord_b2_email = _create_scoped_user(
        client, admin_csrf, role=ROLE_COORDINATOR, constituency_id=constituency_id, booth_id=b2_id
    )
    _, auditor_email = _create_scoped_user(
        client, admin_csrf, role=ROLE_AUDITOR, constituency_id=constituency_id
    )
    _logout(client, admin_csrf)

    # 4. Field worker creates 3 anonymous interviews on booth 1:
    #    - Interview A: Completed (V1 + V2 submitted)
    #    - Interview B: Consent Declined
    #    - Interview C: Visit 1 Draft (not submitted)
    fw_csrf = _login(client, fw_email)

    # Verify FIELD_WORKER cannot access Admin Booth Operations
    assert client.get("/api/v1/operations/booths").status_code == 403

    def _start_anon() -> str:
        r = client.post(
            "/api/v1/me/interviews",
            headers={"X-CSRF-Token": fw_csrf},
            json={"booth_id": b1_id},
        )
        assert r.status_code == 201, r.text
        return r.json()["id"]

    asg_completed = _start_anon()
    asg_declined = _start_anon()
    asg_draft = _start_anon()

    # Interview A: Grant consent -> V1 submit -> V2 submit
    assert (
        client.post(
            "/api/v1/consent/record",
            headers={"X-CSRF-Token": fw_csrf},
            json={
                "assignment_id": asg_completed,
                "consent_version_id": cv_id,
                "outcome": "granted",
            },
        ).status_code
        == 201
    )
    v1_a = client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": asg_completed, "visit_number": 1, "survey_version_id": sv_id},
    ).json()
    assert (
        client.post(
            f"/api/v1/visits/{v1_a['id']}/submit",
            headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": f"idem-{uuid4().hex}"},
            json={
                "version_lock": v1_a["version_lock"],
                "answers": [{"question_id": q1_id, "option_ids": [q1_opt_id]}],
            },
        ).status_code
        == 200
    )
    v2_a = client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": asg_completed, "visit_number": 2, "survey_version_id": sv_id},
    ).json()
    assert (
        client.post(
            f"/api/v1/visits/{v2_a['id']}/submit",
            headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": f"idem-{uuid4().hex}"},
            json={
                "version_lock": v2_a["version_lock"],
                "answers": [{"question_id": q2_id, "yes_no_value": True}],
            },
        ).status_code
        == 200
    )

    # Interview B: Decline consent
    assert (
        client.post(
            "/api/v1/consent/record",
            headers={"X-CSRF-Token": fw_csrf},
            json={
                "assignment_id": asg_declined,
                "consent_version_id": cv_id,
                "outcome": "declined",
            },
        ).status_code
        == 201
    )

    # Interview C: Grant consent -> V1 draft only
    assert (
        client.post(
            "/api/v1/consent/record",
            headers={"X-CSRF-Token": fw_csrf},
            json={"assignment_id": asg_draft, "consent_version_id": cv_id, "outcome": "granted"},
        ).status_code
        == 201
    )
    v1_c = client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": asg_draft, "visit_number": 1, "survey_version_id": sv_id},
    ).json()
    assert (
        client.put(
            f"/api/v1/visits/{v1_c['id']}/draft",
            headers={"X-CSRF-Token": fw_csrf},
            json={
                "version_lock": v1_c["version_lock"],
                "answers": [{"question_id": q1_id, "option_ids": [q1_opt_id]}],
            },
        ).status_code
        == 200
    )
    _logout(client, fw_csrf)

    # 5. Admin verifies Constituency Overview & Booth Registry
    admin_csrf = _login(client, admin.email)
    reg = client.get(
        f"/api/v1/operations/booths?constituency_id={constituency_id}&sort_by=interviews&sort_dir=desc"
    )
    assert reg.status_code == 200, reg.text
    data = reg.json()
    ov = data["overview"]
    assert ov["registered_booths"] == 3
    assert ov["assigned_booths"] == 1
    assert ov["unassigned_booths"] == 2
    assert ov["interviews_started"] == 3
    # Consent refusal is NEVER counted as submitted; draft is NEVER counted as completed
    assert ov["submitted_interviews"] == 1
    assert ov["draft_interviews"] == 1
    assert ov["consent_declined_sessions"] == 1
    assert ov["completed_interviews"] == 1
    assert ov["visit_1_submitted"] == 1
    assert ov["visit_2_submitted"] == 1
    assert ov["visit_1_completion_pct"] == 33.33
    assert ov["visit_2_completion_pct"] == 33.33
    assert ov["overall_operational_coverage_pct"] == 33.33

    # First sorted row must be AC01-001
    top_booth = data["items"][0]
    assert top_booth["booth_id"] == b1_id
    assert top_booth["interview_count"] == 3
    assert top_booth["assigned_surveyor_count"] == 1
    assert "Synthetic FIELD_WORKER User" in top_booth["assigned_surveyors"]
    assert top_booth["completion_state"] == "DRAFT"

    # Server-side search & filter
    search_res = client.get(
        f"/api/v1/operations/booths?constituency_id={constituency_id}&q=Tiracol&assigned=assigned"
    )
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1
    assert search_res.json()["items"][0]["booth_code"] == "AC01-001"

    # 6. Admin opens Booth Detail Workspace for AC01-001
    b_detail = client.get(f"/api/v1/operations/booths/{b1_id}")
    assert b_detail.status_code == 200, b_detail.text
    bd = b_detail.json()
    assert bd["booth_code"] == "AC01-001"
    assert bd["metadata_verification"] == "VERIFIED"
    assert bd["coordinate_availability"] == "UNAVAILABLE"
    assert bd["analytics"]["started"] == 3
    assert bd["analytics"]["submitted"] == 1
    assert bd["analytics"]["declined"] == 1
    assert bd["analytics"]["draft"] == 1
    assert bd["analytics"]["completed"] == 1
    assert len(bd["interviews"]) == 3

    states_by_asg = {i["assignment_id"]: i["completion_state"] for i in bd["interviews"]}
    assert states_by_asg[asg_completed] == "COMPLETED"
    assert states_by_asg[asg_declined] == "CONSENT_DECLINED"
    assert states_by_asg[asg_draft] == "DRAFT"

    # 7. Admin opens Interview Detail for Completed & Consent-Declined interviews
    idet_completed = client.get(f"/api/v1/operations/interviews/{asg_completed}")
    assert idet_completed.status_code == 200, idet_completed.text
    ic = idet_completed.json()
    assert ic["completion_state"] == "COMPLETED"
    assert ic["consent_status"] == "granted"
    assert len(ic["visits"]) == 2
    assert ic["visits"][0]["validation_status"] == "valid_complete"
    assert ic["visits"][1]["validation_status"] == "valid_complete"
    assert len(ic["audit_history"]) >= 3
    assert FORBIDDEN_PII_KEYS.isdisjoint(set(ic.keys()))

    idet_declined = client.get(f"/api/v1/operations/interviews/{asg_declined}")
    assert idet_declined.status_code == 200, idet_declined.text
    id_dec = idet_declined.json()
    assert id_dec["completion_state"] == "CONSENT_DECLINED"
    assert id_dec["consent_status"] == "declined"
    assert id_dec["visits"] == []
    assert FORBIDDEN_PII_KEYS.isdisjoint(set(id_dec.keys()))
    _logout(client, admin_csrf)

    # 8. Out-of-scope COORDINATOR (scoped only to booth 2) cannot see booth 1
    coord_csrf = _login(client, coord_b2_email)
    c_reg = client.get(f"/api/v1/operations/booths?constituency_id={constituency_id}")
    assert c_reg.status_code == 200
    assert c_reg.json()["total"] == 1
    assert c_reg.json()["items"][0]["booth_id"] == b2_id
    assert client.get(f"/api/v1/operations/booths/{b1_id}").status_code == 404
    assert client.get(f"/api/v1/operations/interviews/{asg_completed}").status_code == 404
    _logout(client, coord_csrf)

    # 9. AUDITOR has read-only constituency scope without surveyor personal names
    aud_csrf = _login(client, auditor_email)
    a_reg = client.get(f"/api/v1/operations/booths?constituency_id={constituency_id}")
    assert a_reg.status_code == 200
    assert a_reg.json()["total"] == 3
    b1_aud = next(r for r in a_reg.json()["items"] if r["booth_id"] == b1_id)
    assert b1_aud["assigned_surveyors"] == []
    assert b1_aud["assigned_surveyor_count"] == 1
    _logout(client, aud_csrf)
