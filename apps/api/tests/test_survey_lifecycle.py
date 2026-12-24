from uuid import uuid4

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
    ROLE_RESEARCHER,
)
from mapu_api.modules.organisation.models import (
    User,
    UserRole,
)
from mapu_api.modules.surveys.models import Response, Visit

pytestmark = pytest.mark.integration

TEST_PASSWORD = "Synthetic!Password#2026"


def _create_admin(db: Session) -> User:
    admin = User(
        email=f"syn-admin-{uuid4()}@example.invalid",
        display_name="Synthetic Admin",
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


def _sample_questions() -> list[dict]:
    return [
        {
            "question_key": "water_supply",
            "prompt_text": "How reliable is drinking water supply in this area?",
            "question_type": "single_choice",
            "visit_stage": "visit_1",
            "display_order": 1,
            "is_required": True,
            "options": [
                {"option_code": "daily", "option_label": "Daily", "display_order": 1},
                {"option_code": "irregular", "option_label": "Irregular", "display_order": 2},
            ],
        },
        {
            "question_key": "priority_issues",
            "prompt_text": "Which local infrastructure issues need attention?",
            "question_type": "multiple_choice",
            "visit_stage": "visit_1",
            "display_order": 2,
            "is_required": True,
            "options": [
                {"option_code": "roads", "option_label": "Roads", "display_order": 1},
                {"option_code": "drainage", "option_label": "Drainage", "display_order": 2},
                {"option_code": "lighting", "option_label": "Street Lighting", "display_order": 3},
            ],
        },
        {
            "question_key": "clinic_access",
            "prompt_text": "Is a primary health centre accessible within 3 km?",
            "question_type": "yes_no",
            "visit_stage": "visit_2",
            "display_order": 3,
            "is_required": True,
            "options": [],
        },
        {
            "question_key": "wait_days",
            "prompt_text": "Typical days to resolve a civic complaint (0-90)?",
            "question_type": "numeric",
            "visit_stage": "visit_2",
            "display_order": 4,
            "is_required": True,
            "validation_rules": {"min": 0, "max": 90},
            "options": [],
        },
    ]


def test_questionnaire_validation_and_immutability(
    api_client: TestClient, db_session: Session
) -> None:
    admin = _create_admin(db_session)
    admin_csrf = _login(api_client, admin.email)

    # Admin creates Researcher
    res_u = api_client.post(
        "/api/v1/users",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "email": f"syn-res-{uuid4()}@example.invalid",
            "display_name": "Synthetic Researcher",
            "password": TEST_PASSWORD,
            "status": "active",
        },
    )
    assert res_u.status_code == 201
    res_id = res_u.json()["id"]
    res_email = res_u.json()["email"]
    assert (
        api_client.post(
            f"/api/v1/users/{res_id}/roles",
            headers={"X-CSRF-Token": admin_csrf},
            json={"role_code": ROLE_RESEARCHER},
        ).status_code
        == 201
    )

    res_csrf = _login(api_client, res_email)

    # Empty questionnaire rejected on publish
    empty_sv = api_client.post(
        "/api/v1/questionnaires",
        headers={"X-CSRF-Token": res_csrf},
        json={"code": f"SYN-Q-{uuid4().hex[:6]}", "title": "Empty Draft", "questions": []},
    )
    assert empty_sv.status_code == 201
    empty_id = empty_sv.json()["id"]
    assert (
        api_client.post(
            f"/api/v1/questionnaires/{empty_id}/publish",
            headers={"X-CSRF-Token": res_csrf},
        ).status_code
        == 422
    )

    # Create valid questionnaire, validate, submit-review, publish
    sv = api_client.post(
        "/api/v1/questionnaires",
        headers={"X-CSRF-Token": res_csrf},
        json={
            "code": f"SYN-Q-{uuid4().hex[:6]}",
            "title": "Pilot Community Survey",
            "questions": _sample_questions(),
        },
    )
    assert sv.status_code == 201
    sv_id = sv.json()["id"]

    val = api_client.post(
        f"/api/v1/questionnaires/{sv_id}/validate",
        headers={"X-CSRF-Token": res_csrf},
    )
    assert val.status_code == 200
    assert val.json()["valid"] is True

    pub = api_client.post(
        f"/api/v1/questionnaires/{sv_id}/publish",
        headers={"X-CSRF-Token": res_csrf},
    )
    assert pub.status_code == 200
    assert pub.json()["status"] == "published"

    # Published version is immutable
    edit_pub = api_client.put(
        f"/api/v1/questionnaires/{sv_id}",
        headers={"X-CSRF-Token": res_csrf},
        json={"title": "Mutated", "questions": _sample_questions()},
    )
    assert edit_pub.status_code == 409
    assert edit_pub.json()["code"] == "VERSION_IMMUTABLE"

    # Clone creates v2 draft
    cloned = api_client.post(
        f"/api/v1/questionnaires/{sv_id}/clone",
        headers={"X-CSRF-Token": res_csrf},
    )
    assert cloned.status_code == 201
    assert cloned.json()["version_number"] == 2
    assert cloned.json()["status"] == "draft"


def test_end_to_end_two_visit_and_refusal_workflows(
    api_client: TestClient, db_session: Session
) -> None:
    # 1. Admin creates constituency, booths, users, roles, scopes
    admin = _create_admin(db_session)
    admin_csrf = _login(api_client, admin.email)

    c1 = api_client.post(
        "/api/v1/constituencies",
        headers={"X-CSRF-Token": admin_csrf},
        json={"code": f"SYN-C-{uuid4().hex[:6]}", "name": "Synthetic Constituency"},
    ).json()
    b1 = api_client.post(
        "/api/v1/booths",
        headers={"X-CSRF-Token": admin_csrf},
        json={"constituency_id": c1["id"], "code": "B01", "display_name": "Booth 01"},
    ).json()
    b2 = api_client.post(
        "/api/v1/booths",
        headers={"X-CSRF-Token": admin_csrf},
        json={"constituency_id": c1["id"], "code": "B02", "display_name": "Booth 02"},
    ).json()

    def _provision(role: str, booth_id: str | None) -> dict:
        u = api_client.post(
            "/api/v1/users",
            headers={"X-CSRF-Token": admin_csrf},
            json={
                "email": f"syn-{role.lower()}-{uuid4().hex[:6]}@example.invalid",
                "display_name": f"Synthetic {role}",
                "password": TEST_PASSWORD,
                "status": "active",
            },
        ).json()
        api_client.post(
            f"/api/v1/users/{u['id']}/roles",
            headers={"X-CSRF-Token": admin_csrf},
            json={"role_code": role},
        )
        api_client.post(
            f"/api/v1/users/{u['id']}/scopes",
            headers={"X-CSRF-Token": admin_csrf},
            json={"constituency_id": c1["id"], "booth_id": booth_id},
        )
        return u

    researcher = _provision(ROLE_RESEARCHER, None)
    coordinator = _provision(ROLE_COORDINATOR, b1["id"])
    fw1 = _provision(ROLE_FIELD_WORKER, b1["id"])
    fw2_other_booth = _provision(ROLE_FIELD_WORKER, b2["id"])
    auditor = _provision(ROLE_AUDITOR, None)

    # 2. Researcher publishes questionnaire
    res_csrf = _login(api_client, researcher["email"])
    sv = api_client.post(
        "/api/v1/questionnaires",
        headers={"X-CSRF-Token": res_csrf},
        json={
            "code": f"SYN-E2E-{uuid4().hex[:6]}",
            "title": "E2E Pilot Instrument",
            "questions": _sample_questions(),
        },
    ).json()
    pub_sv = api_client.post(
        f"/api/v1/questionnaires/{sv['id']}/publish",
        headers={"X-CSRF-Token": res_csrf},
    ).json()
    q_by_key = {q["question_key"]: q for q in pub_sv["questions"]}

    # 3. Coordinator generates 2 random household references in b1 & assigns to fw1
    coord_csrf = _login(api_client, coordinator["email"])
    refs = api_client.post(
        "/api/v1/references",
        headers={"X-CSRF-Token": coord_csrf},
        json={"booth_id": b1["id"], "count": 2, "is_synthetic": True},
    )
    assert refs.status_code == 201
    ref_ok, ref_decline = refs.json()

    # Out-of-scope worker cannot be assigned to b1
    bad_assign = api_client.post(
        "/api/v1/assignments",
        headers={"X-CSRF-Token": coord_csrf},
        json={"household_reference_id": ref_ok["id"], "field_worker_id": fw2_other_booth["id"]},
    )
    assert bad_assign.status_code == 400
    assert bad_assign.json()["code"] == "WORKER_OUT_OF_SCOPE"

    a1 = api_client.post(
        "/api/v1/assignments",
        headers={"X-CSRF-Token": coord_csrf},
        json={"household_reference_id": ref_ok["id"], "field_worker_id": fw1["id"]},
    ).json()
    a2_decline = api_client.post(
        "/api/v1/assignments",
        headers={"X-CSRF-Token": coord_csrf},
        json={"household_reference_id": ref_decline["id"], "field_worker_id": fw1["id"]},
    ).json()

    # 4. Field Worker 1 signs in
    fw_csrf = _login(api_client, fw1["email"])
    my_assigns = api_client.get("/api/v1/me/assignments").json()
    assert {a["id"] for a in my_assigns} == {a1["id"], a2_decline["id"]}

    # Cannot start Visit 1 before consent
    no_consent = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": a1["id"], "visit_number": 1},
    )
    assert no_consent.status_code == 403
    assert no_consent.json()["code"] == "CONSENT_REQUIRED"

    # Active consent notice
    consent_ver = api_client.get("/api/v1/consent/active").json()

    # 5. Grant consent for a1
    c_grant = api_client.post(
        "/api/v1/consent/record",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "assignment_id": a1["id"],
            "consent_version_id": consent_ver["id"],
            "outcome": "granted",
        },
    )
    assert c_grant.status_code == 201

    # Start Visit 1
    v1 = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": a1["id"], "visit_number": 1, "survey_version_id": pub_sv["id"]},
    ).json()
    assert v1["visit_number"] == 1
    assert v1["version_lock"] == 1

    # Save partial draft
    q1 = q_by_key["water_supply"]
    q2 = q_by_key["priority_issues"]
    saved = api_client.put(
        f"/api/v1/visits/{v1['id']}/draft",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "version_lock": 1,
            "answers": [{"question_id": q1["id"], "option_ids": [q1["options"][0]["id"]]}],
        },
    )
    assert saved.status_code == 200
    assert saved.json()["version_lock"] == 2

    # Stale version_lock rejected
    stale = api_client.put(
        f"/api/v1/visits/{v1['id']}/draft",
        headers={"X-CSRF-Token": fw_csrf},
        json={"version_lock": 1, "answers": []},
    )
    assert stale.status_code == 409
    assert stale.json()["code"] == "VERSION_CONFLICT"

    # Resume draft recovers saved answer
    resumed = api_client.get(f"/api/v1/visits/{v1['id']}").json()
    assert len(resumed["answers"]) == 2
    resumed_by_id = {answer["question_id"]: answer for answer in resumed["answers"]}
    assert resumed_by_id[q1["id"]]["option_ids"]
    assert resumed_by_id[q2["id"]]["option_ids"] == []
    assert resumed_by_id[q2["id"]]["text_value"] is None

    # Submit Visit 1 with both required Visit 1 answers & Idempotency-Key
    idem_v1 = f"idem-v1-{uuid4()}"
    sub_v1 = api_client.post(
        f"/api/v1/visits/{v1['id']}/submit",
        headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": idem_v1},
        json={
            "version_lock": 2,
            "answers": [
                {"question_id": q1["id"], "option_ids": [q1["options"][0]["id"]]},
                {
                    "question_id": q2["id"],
                    "option_ids": [q2["options"][0]["id"], q2["options"][2]["id"]],
                },
            ],
        },
    )
    assert sub_v1.status_code == 200
    assert sub_v1.json()["status"] == "submitted"

    # Idempotent retry returns same receipt
    retry_v1 = api_client.post(
        f"/api/v1/visits/{v1['id']}/submit",
        headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": idem_v1},
        json={},
    )
    assert retry_v1.status_code == 200
    assert retry_v1.json()["visit_id"] == v1["id"]

    # Start and submit Visit 2
    v2 = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": a1["id"], "visit_number": 2},
    ).json()
    assert v2["survey_version_id"] == pub_sv["id"]

    q3 = q_by_key["clinic_access"]
    q4 = q_by_key["wait_days"]
    sub_v2 = api_client.post(
        f"/api/v1/visits/{v2['id']}/submit",
        headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": f"idem-v2-{uuid4()}"},
        json={
            "version_lock": 1,
            "answers": [
                {"question_id": q3["id"], "yes_no_value": True},
                {"question_id": q4["id"], "numeric_value": 12},
            ],
        },
    )
    assert sub_v2.status_code == 200
    assert sub_v2.json()["status"] == "submitted"

    # My Submissions shows both submitted visits
    my_subs = api_client.get("/api/v1/me/submissions").json()
    assert len(my_subs) == 2
    assert all(s["status"] == "submitted" for s in my_subs)

    # 6. Refusal path for a2_decline
    c_dec = api_client.post(
        "/api/v1/consent/record",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "assignment_id": a2_decline["id"],
            "consent_version_id": consent_ver["id"],
            "outcome": "declined",
        },
    )
    assert c_dec.status_code == 201
    assert c_dec.json()["outcome"] == "declined"

    # Zero Visit or Response rows created for declined reference
    dec_visits = list(
        db_session.scalars(select(Visit).where(Visit.household_reference_id == ref_decline["id"]))
    )
    assert dec_visits == []
    # Cannot start Visit 1 after refusal
    after_refusal = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": a2_decline["id"], "visit_number": 1},
    )
    assert after_refusal.status_code == 409
    assert after_refusal.json()["code"] == "CONSENT_DECLINED"

    # 7. Out-of-scope worker cannot access fw1's visit
    _login(api_client, fw2_other_booth["email"])
    assert api_client.get(f"/api/v1/visits/{v1['id']}").status_code == 404

    # 8. Coordinator sees operational progress
    _login(api_client, coordinator["email"])
    coord_subs = api_client.get("/api/v1/submissions").json()
    assert len(coord_subs) == 2

    # 9. Auditor sees audit trail without modifying responses
    _login(api_client, auditor["email"])
    audit_events = api_client.get("/api/v1/audit-events?limit=50").json()["items"]
    actions = {e["action"] for e in audit_events}
    assert "questionnaire.published" in actions
    assert "consent.granted" in actions
    assert "consent.declined" in actions
    assert "visit_1.submitted" in actions
    assert "submission.completed" in actions
    assert (
        len(
            db_session.scalars(
                select(Response).where(Response.visit_id.in_([v1["id"], v2["id"]]))
            ).all()
        )
        == 4
    )
