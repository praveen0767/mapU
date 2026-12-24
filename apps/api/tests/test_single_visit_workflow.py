"""Integration tests for single-visit survey workflow (MANDREM-COMM-RES v3) and legacy v1/v2 compatibility."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import (
    ROLE_ADMIN,
    ROLE_FIELD_WORKER,
    ROLE_RESEARCHER,
)
from mapu_api.modules.assignments.models import BoothElector
from mapu_api.modules.consent.models import ConsentVersion
from mapu_api.modules.organisation.models import User, UserGeographicScope, UserRole
from mapu_api.modules.questionnaires.templates import MANDREM_TEMPLATE_CODE

pytestmark = pytest.mark.integration

TEST_PASSWORD = "Synthetic!Password#2026"


def test_single_visit_workflow_completion_validation_idempotency_and_admin_ops(
    api_client: TestClient, db_session: Session
) -> None:
    admin = User(
        email=f"syn-sv-admin-{uuid4().hex[:8]}@example.invalid",
        display_name="Synthetic SV Admin",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    researcher = User(
        email=f"syn-sv-res-{uuid4().hex[:8]}@example.invalid",
        display_name="Synthetic SV Researcher",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    fw = User(
        email=f"syn-sv-fw-{uuid4().hex[:8]}@example.invalid",
        display_name="Synthetic SV Surveyor",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    db_session.add_all([admin, researcher, fw])
    db_session.flush()
    db_session.add_all(
        [
            UserRole(user_id=admin.id, role_code=ROLE_ADMIN),
            UserRole(user_id=researcher.id, role_code=ROLE_RESEARCHER),
            UserRole(user_id=fw.id, role_code=ROLE_FIELD_WORKER),
        ]
    )
    cv = ConsentVersion(
        version=f"v1.0-sv-{uuid4().hex[:6]}",
        locale="en",
        title="Synthetic Single-Visit Consent",
        notice_text="Voluntary consent notice for synthetic single-visit test.",
        content_hash=uuid4().hex,
    )
    db_session.add(cv)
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
        json={"code": f"AC-SV-{uuid4().hex[:4].upper()}", "name": "Mandrem SV Test"},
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

    elector = BoothElector(
        booth_id=UUID(b["id"]),
        serial_number=1,
        full_name="Synthetic Test Elector",
        house_no="101",
        section_name="Tiracol Main",
        address="H.No 101, Tiracol Main, Mandrem",
        availability_status="available",
        is_synthetic=True,
    )
    db_session.add(elector)
    db_session.add_all(
        [
            UserGeographicScope(user_id=admin.id, constituency_id=UUID(c["id"])),
            UserGeographicScope(user_id=researcher.id, constituency_id=UUID(c["id"])),
            UserGeographicScope(
                user_id=fw.id, constituency_id=UUID(c["id"]), booth_id=UUID(b["id"])
            ),
        ]
    )
    db_session.commit()

    # 1. Publish current Mandrem template (7 items, all visit_1)
    res_csrf = _login(researcher.email)
    tpl = api_client.get("/api/v1/questionnaires/templates/mandrem-community-research").json()
    tpl["code"] = f"{MANDREM_TEMPLATE_CODE}-{uuid4().hex[:6].upper()}"
    assert len(tpl["questions"]) == 7
    assert all(q["visit_stage"] == "visit_1" for q in tpl["questions"])

    sv = api_client.post(
        "/api/v1/questionnaires", headers={"X-CSRF-Token": res_csrf}, json=tpl
    ).json()
    assert sv["workflow"]["workflow_mode"] == "single_visit"
    assert sv["workflow"]["visit_count"] == 1
    assert sv["workflow"]["requires_visit_2"] is False
    assert sv["workflow"]["required_visit_stages"] == ["visit_1"]

    assert (
        api_client.post(
            f"/api/v1/questionnaires/{sv['id']}/submit-review",
            headers={"X-CSRF-Token": res_csrf},
        ).status_code
        == 200
    )
    assert (
        api_client.post(
            f"/api/v1/questionnaires/{sv['id']}/publish",
            headers={"X-CSRF-Token": res_csrf},
        ).status_code
        == 200
    )

    # 2. Surveyor starts person-linked interview & records consent
    fw_csrf = _login(fw.email)
    asg = api_client.post(
        "/api/v1/me/interviews",
        headers={"X-CSRF-Token": fw_csrf},
        json={"booth_id": b["id"], "elector_id": str(elector.id), "is_synthetic": True},
    )
    assert asg.status_code in (200, 201), asg.text
    asg_data = asg.json()
    assert asg_data["elector_name"] == "Synthetic Test Elector"
    assert asg_data["short_address"]

    assert (
        api_client.post(
            "/api/v1/consent/record",
            headers={"X-CSRF-Token": fw_csrf},
            json={
                "assignment_id": asg_data["id"],
                "consent_version_id": str(cv.id),
                "outcome": "granted",
            },
        ).status_code
        == 201
    )

    # 3. Start Visit 1 -> returns single_visit metadata + voter name/short_address
    v1 = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": asg_data["id"], "visit_number": 1, "survey_version_id": sv["id"]},
    ).json()
    assert v1["workflow_mode"] == "single_visit"
    assert v1["requires_visit_2"] is False
    assert v1["elector_name"] == "Synthetic Test Elector"
    assert v1["short_address"]
    assert v1["respondent_name"] is None

    q_by_key = {q["question_key"]: q for q in sv["questions"]}
    opt_by_key = {k: {o["option_code"]: o["id"] for o in q["options"]} for k, q in q_by_key.items()}

    # 4. Duplicate 1st/2nd priority choice rejected (422)
    dup_res = api_client.put(
        f"/api/v1/visits/{v1['id']}/draft",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "version_lock": v1["version_lock"],
            "answers": [
                {
                    "question_id": q_by_key["first_priority_issue"]["id"],
                    "option_ids": [opt_by_key["first_priority_issue"]["drinking_water"]],
                },
                {
                    "question_id": q_by_key["second_priority_issue"]["id"],
                    "option_ids": [opt_by_key["second_priority_issue"]["drinking_water"]],
                },
            ],
        },
    )
    assert dup_res.status_code == 422

    # Name is rejected until its separate, optional consent is recorded.
    name_without_consent = api_client.put(
        f"/api/v1/visits/{v1['id']}/draft",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "version_lock": v1["version_lock"],
            "answers": [],
            "respondent_name": "Synthetic Respondent",
            "respondent_name_consent": False,
        },
    )
    assert name_without_consent.status_code == 422
    assert name_without_consent.json()["code"] == "RESPONDENT_NAME_CONSENT_REQUIRED"

    # 5. Save partial draft & reload -> answers and separately consented name survive.
    draft_res = api_client.put(
        f"/api/v1/visits/{v1['id']}/draft",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "version_lock": v1["version_lock"],
            "respondent_name": "Synthetic Respondent",
            "respondent_name_consent": True,
            "answers": [
                {
                    "question_id": q_by_key["major_community_issues"]["id"],
                    "option_ids": [opt_by_key["major_community_issues"]["drinking_water"]],
                }
            ],
        },
    )
    assert draft_res.status_code == 200
    reloaded = api_client.get(f"/api/v1/visits/{v1['id']}").json()
    assert len(reloaded["answers"]) == len(sv["questions"])
    blank_answers = [answer for answer in reloaded["answers"] if answer["text_value"] is None]
    assert blank_answers
    assert reloaded["respondent_name"] == "Synthetic Respondent"
    assert reloaded["respondent_name_consent_at"] is not None
    assert reloaded["version_lock"] == 2

    # 6. Submit all 7 answers -> completes workflow in ONE visit!
    full_answers = [
        {
            "question_id": q_by_key["major_community_issues"]["id"],
            "option_ids": [opt_by_key["major_community_issues"]["drinking_water"]],
        },
        {
            "question_id": q_by_key["first_priority_issue"]["id"],
            "option_ids": [opt_by_key["first_priority_issue"]["drinking_water"]],
        },
        {
            "question_id": q_by_key["second_priority_issue"]["id"],
            "option_ids": [opt_by_key["second_priority_issue"]["roads_transportation"]],
        },
        {
            "question_id": q_by_key["node_influencers"]["id"],
            "text_value": "Ramesh Naik - 9822000001",
        },
        {
            "question_id": q_by_key["political_active_people"]["id"],
            "text_value": "Sunita Sawant - 9822000002",
        },
        {
            "question_id": q_by_key["community_government_sentiment"]["id"],
            "option_ids": [opt_by_key["community_government_sentiment"]["with_government"]],
        },
        {
            "question_id": q_by_key["voter_classification"]["id"],
            "option_ids": [opt_by_key["voter_classification"]["green"]],
        },
    ]
    idem = str(uuid4())
    sub = api_client.post(
        f"/api/v1/visits/{v1['id']}/submit",
        headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": idem},
        json={
            "version_lock": reloaded["version_lock"],
            "answers": full_answers,
            "respondent_name": "Synthetic Respondent",
            "respondent_name_consent": True,
        },
    )
    assert sub.status_code == 200, sub.text
    receipt = sub.json()
    assert receipt["workflow_mode"] == "single_visit"
    assert receipt["requires_visit_2"] is False
    assert receipt["assignment_completed"] is True

    # Idempotent retry returns same receipt without duplicate records
    sub_retry = api_client.post(
        f"/api/v1/visits/{v1['id']}/submit",
        headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": idem},
        json={"version_lock": reloaded["version_lock"], "answers": full_answers},
    )
    assert sub_retry.status_code == 200
    assert sub_retry.json()["visit_id"] == receipt["visit_id"]

    # Visit 2 is explicitly rejected for single-visit version
    v2_blocked = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": asg_data["id"], "visit_number": 2},
    )
    assert v2_blocked.status_code == 409
    assert v2_blocked.json()["code"] == "VISIT_2_NOT_APPLICABLE"

    # Surveyor dashboard shows completed=1, visit_2_pending=0
    dash = api_client.get("/api/v1/me/dashboard").json()
    assert dash["interviews_completed"] == 1
    assert dash["visit_2_pending"] == 0
    assert dash["visit_2_followups"] == []

    # Surveyor cannot access GAPPA (403)
    assert (
        api_client.post(
            "/api/v1/gappa/chat",
            headers={"X-CSRF-Token": fw_csrf},
            json={"message": "Survey completion?"},
        ).status_code
        == 403
    )
    assert api_client.get(f"/api/v1/operations/submissions/{v1['id']}").status_code == 403

    # Admin Operations & Booth Operations reflect single-visit COMPLETED (not VISIT_2_PENDING)
    _login(admin.email)
    admin_detail = api_client.get(f"/api/v1/operations/submissions/{v1['id']}")
    assert admin_detail.status_code == 200, admin_detail.text
    assert admin_detail.json()["respondent_name"] == "Synthetic Respondent"
    named_search = api_client.get("/api/v1/operations/submissions?q=Synthetic%20Respondent")
    assert named_search.status_code == 200, named_search.text
    assert named_search.json()["items"][0]["respondent_name"] == "Synthetic Respondent"
    ops = api_client.get(
        f"/api/v1/operations/summary?constituency_id={c['id']}&survey_version_id={sv['id']}"
    ).json()
    assert ops["completed_assignments"] == 1
    assert ops["visit_1_submitted"] == 1
    assert ops["visit_2_submitted"] == 0

    b_ops = api_client.get(f"/api/v1/operations/booths/{b['id']}").json()
    assert b_ops["completion_state"] == "COMPLETED"
    assert b_ops["analytics"]["completed"] == 1
    assert b_ops["interviews"][0]["completion_state"] == "COMPLETED"
    assert b_ops["interviews"][0]["submission_status"] == "Completed (Single Visit)"
    assert b_ops["interviews"][0]["elector_name"] == "Synthetic Test Elector"
