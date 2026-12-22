"""End-to-end PostgreSQL tests for the Mandrem 5-question community research instrument."""

from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import (
    ROLE_ADMIN,
    ROLE_COORDINATOR,
    ROLE_FIELD_WORKER,
    ROLE_RESEARCHER,
)
from mapu_api.modules.organisation.models import User, UserRole
from mapu_api.modules.questionnaires.templates import MANDREM_TEMPLATE_CODE
from mapu_api.modules.surveys.models import Response, Visit

pytestmark = pytest.mark.integration

TEST_PASSWORD = "Synthetic!Password#2026"


def _create_admin(db: Session) -> User:
    admin = User(
        email=f"syn-mres-admin-{uuid4()}@example.invalid",
        display_name="Synthetic Mandrem Admin",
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


def _build_option_lookup(sv_detail: dict) -> dict[str, tuple[str, dict[str, str]]]:
    lookup: dict[str, tuple[str, dict[str, str]]] = {}
    for q in sv_detail["questions"]:
        lookup[q["question_key"]] = (
            q["id"],
            {o["option_code"]: o["id"] for o in q["options"]},
        )
    return lookup


def test_mandrem_five_question_lifecycle_priority_validation_intelligence_and_rbac(
    db_session: Session,
    api_client: TestClient,
) -> None:
    admin = _create_admin(db_session)
    admin_csrf = _login(api_client, admin.email)

    # 1. Create Mandrem AC-01 synthetic constituency + authorised booth + unrelated booth
    c1 = api_client.post(
        "/api/v1/constituencies",
        headers={"X-CSRF-Token": admin_csrf},
        json={"code": f"AC-01-SYN-{uuid4().hex[:6].upper()}", "name": "Mandrem Synthetic"},
    )
    assert c1.status_code == 201, c1.text
    c1_id = c1.json()["id"]

    c2 = api_client.post(
        "/api/v1/constituencies",
        headers={"X-CSRF-Token": admin_csrf},
        json={"code": f"AC-02-SYN-{uuid4().hex[:6].upper()}", "name": "Other Synthetic"},
    )
    assert c2.status_code == 201
    c2_id = c2.json()["id"]

    b1 = api_client.post(
        "/api/v1/booths",
        headers={"X-CSRF-Token": admin_csrf},
        json={"constituency_id": c1_id, "code": "AC01-001", "display_name": "Booth 1 Synthetic"},
    )
    assert b1.status_code == 201
    b1_id = b1.json()["id"]

    b_other = api_client.post(
        "/api/v1/booths",
        headers={"X-CSRF-Token": admin_csrf},
        json={"constituency_id": c2_id, "code": "AC02-001", "display_name": "Other Booth"},
    )
    assert b_other.status_code == 201
    b_other_id = b_other.json()["id"]

    # Create Researcher, Coordinator, and Field Worker scoped to Mandrem synthetic booth
    def _provision(role_code: str, booth_id: str | None) -> tuple[str, str]:
        email = f"syn-{role_code.lower()}-{uuid4()}@example.invalid"
        u_res = api_client.post(
            "/api/v1/users",
            headers={"X-CSRF-Token": admin_csrf},
            json={
                "email": email,
                "display_name": f"Synthetic {role_code}",
                "password": TEST_PASSWORD,
                "status": "active",
            },
        )
        assert u_res.status_code == 201, u_res.text
        uid = u_res.json()["id"]
        assert (
            api_client.post(
                f"/api/v1/users/{uid}/roles",
                headers={"X-CSRF-Token": admin_csrf},
                json={"role_code": role_code},
            ).status_code
            == 201
        )
        assert (
            api_client.post(
                f"/api/v1/users/{uid}/scopes",
                headers={"X-CSRF-Token": admin_csrf},
                json={"constituency_id": c1_id, "booth_id": booth_id},
            ).status_code
            == 201
        )
        return uid, email

    _res_id, res_email = _provision(ROLE_RESEARCHER, None)
    _coord_id, coord_email = _provision(ROLE_COORDINATOR, b1_id)
    fw_id, fw_email = _provision(ROLE_FIELD_WORKER, b1_id)

    # 2. Fetch approved Mandrem 5-question template as Researcher and create DRAFT
    res_csrf = _login(api_client, res_email)
    tpl_res = api_client.get("/api/v1/questionnaires/templates/mandrem-community-research")
    assert tpl_res.status_code == 200, tpl_res.text
    tpl = tpl_res.json()
    assert tpl["code"] == MANDREM_TEMPLATE_CODE
    assert len(tpl["questions"]) == 7
    keys = [q["question_key"] for q in tpl["questions"]]
    assert keys == [
        "major_community_issues",
        "first_priority_issue",
        "second_priority_issue",
        "node_influencers",
        "political_active_people",
        "community_government_sentiment",
        "voter_classification",
    ]
    assert all(q["visit_stage"] == "visit_1" for q in tpl["questions"])
    assert tpl["questions"][2]["validation_rules"] == {"must_differ_from": "first_priority_issue"}

    # Use unique instrument code per test run so we never interfere with other versions
    inst_code = f"{MANDREM_TEMPLATE_CODE}-{uuid4().hex[:6].upper()}"
    tpl["code"] = inst_code

    draft_res = api_client.post(
        "/api/v1/questionnaires",
        headers={"X-CSRF-Token": res_csrf},
        json=tpl,
    )
    assert draft_res.status_code == 201, draft_res.text
    sv1 = draft_res.json()
    sv1_id = sv1["id"]
    assert sv1["status"] == "draft"
    assert sv1["version_number"] == 1

    # Validate draft succeeds
    val_res = api_client.post(
        f"/api/v1/questionnaires/{sv1_id}/validate",
        headers={"X-CSRF-Token": res_csrf},
    )
    assert val_res.status_code == 200 and val_res.json()["valid"] is True

    # Submit for review
    rev_res = api_client.post(
        f"/api/v1/questionnaires/{sv1_id}/submit-review",
        headers={"X-CSRF-Token": res_csrf},
    )
    assert rev_res.status_code == 200 and rev_res.json()["status"] == "in_review"

    # Field worker cannot publish (403)
    fw_csrf = _login(api_client, fw_email)
    fw_pub = api_client.post(
        f"/api/v1/questionnaires/{sv1_id}/publish",
        headers={"X-CSRF-Token": fw_csrf},
    )
    assert fw_pub.status_code == 403

    # Researcher publishes v1 -> immutable
    res_csrf = _login(api_client, res_email)
    pub_res = api_client.post(
        f"/api/v1/questionnaires/{sv1_id}/publish",
        headers={"X-CSRF-Token": res_csrf},
    )
    assert pub_res.status_code == 200 and pub_res.json()["status"] == "published"
    sv1_pub = pub_res.json()

    mut_res = api_client.put(
        f"/api/v1/questionnaires/{sv1_id}",
        headers={"X-CSRF-Token": res_csrf},
        json={"title": "Attempted Silent Edit", "description": None, "questions": tpl["questions"]},
    )
    assert mut_res.status_code == 409

    # 3. Coordinator generates 13 synthetic household references & assigns them (1 refusal + 12 full)
    coord_csrf = _login(api_client, coord_email)
    gen_res = api_client.post(
        "/api/v1/references",
        headers={"X-CSRF-Token": coord_csrf},
        json={"booth_id": b1_id, "count": 13, "is_synthetic": True},
    )
    assert gen_res.status_code == 201, gen_res.text
    refs = gen_res.json()
    assert len(refs) == 13

    assignments = []
    for ref in refs:
        a_res = api_client.post(
            "/api/v1/assignments",
            headers={"X-CSRF-Token": coord_csrf},
            json={"household_reference_id": ref["id"], "field_worker_id": fw_id},
        )
        assert a_res.status_code == 201
        assignments.append(a_res.json())

    # 4. Field Worker workflow checks
    fw_csrf = _login(api_client, fw_email)
    consent_res = api_client.get("/api/v1/consent/active")
    assert consent_res.status_code == 200
    consent_version_id = consent_res.json()["id"]

    # 4a. Consent refusal creates zero visit/response records
    declined_a = assignments[0]
    dec_res = api_client.post(
        "/api/v1/consent/record",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "assignment_id": declined_a["id"],
            "consent_version_id": consent_version_id,
            "outcome": "declined",
        },
    )
    assert dec_res.status_code == 201
    blocked_visit = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "assignment_id": declined_a["id"],
            "visit_number": 1,
            "survey_version_id": sv1_id,
        },
    )
    assert blocked_visit.status_code == 409
    declined_visits = list(
        db_session.scalars(select(Visit).where(Visit.assignment_id == declined_a["id"]))
    )
    assert declined_visits == []

    # 4b. Detailed lifecycle validation on assignment[1]:
    #     - Visit 2 before Visit 1 blocked (409)
    #     - Duplicate priority choice (first == second) rejected on draft & submit (422)
    #     - Draft save + version lock conflict (409) + resume + idempotent submit
    #     - Version pinning across Visit 1 and Visit 2 even after v2 is published
    q_lookup = _build_option_lookup(sv1_pub)
    q1_id, q1_opts = q_lookup["major_community_issues"]
    q2a_id, q2a_opts = q_lookup["first_priority_issue"]
    q2b_id, q2b_opts = q_lookup["second_priority_issue"]
    q3_id, _ = q_lookup["node_influencers"]
    q4_id, _ = q_lookup["political_active_people"]
    q5_id, q5_opts = q_lookup["community_government_sentiment"]
    q6_id, q6_opts = q_lookup["voter_classification"]

    a1 = assignments[1]
    assert (
        api_client.post(
            "/api/v1/consent/record",
            headers={"X-CSRF-Token": fw_csrf},
            json={
                "assignment_id": a1["id"],
                "consent_version_id": consent_version_id,
                "outcome": "granted",
            },
        ).status_code
        == 201
    )

    # Visit 2 cannot start before Visit 1 is submitted
    premature_v2 = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": a1["id"], "visit_number": 2},
    )
    assert premature_v2.status_code == 409

    v1_start = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": a1["id"], "visit_number": 1, "survey_version_id": sv1_id},
    )
    assert v1_start.status_code == 200
    v1_data = v1_start.json()
    v1_id = v1_data["id"]

    # Duplicate priority choice rejected on draft save (422 DUPLICATE_PRIORITY_CHOICE)
    dup_draft = api_client.put(
        f"/api/v1/visits/{v1_id}/draft",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "version_lock": v1_data["version_lock"],
            "answers": [
                {
                    "question_id": q1_id,
                    "option_ids": [q1_opts["drinking_water"], q1_opts["roads_transportation"]],
                },
                {"question_id": q2a_id, "option_ids": [q2a_opts["drinking_water"]]},
                {"question_id": q2b_id, "option_ids": [q2b_opts["drinking_water"]]},
            ],
        },
    )
    assert dup_draft.status_code == 422
    assert dup_draft.json()["code"] == "DUPLICATE_PRIORITY_CHOICE"

    # Valid draft save & resume (all 7 single-visit questions)
    valid_v1_answers = [
        {
            "question_id": q1_id,
            "option_ids": [q1_opts["drinking_water"], q1_opts["roads_transportation"]],
        },
        {"question_id": q2a_id, "option_ids": [q2a_opts["drinking_water"]]},
        {"question_id": q2b_id, "option_ids": [q2b_opts["roads_transportation"]]},
        {"question_id": q3_id, "text_value": "Ramesh Naik - 9822000001"},
        {"question_id": q4_id, "text_value": "Sunita Sawant - 9822000002"},
        {"question_id": q5_id, "option_ids": [q5_opts["with_government"]]},
        {"question_id": q6_id, "option_ids": [q6_opts["green"]]},
    ]
    saved_v1 = api_client.put(
        f"/api/v1/visits/{v1_id}/draft",
        headers={"X-CSRF-Token": fw_csrf},
        json={"version_lock": v1_data["version_lock"], "answers": valid_v1_answers},
    )
    assert saved_v1.status_code == 200
    assert saved_v1.json()["version_lock"] == 2

    # Stale version lock rejected (409)
    stale = api_client.put(
        f"/api/v1/visits/{v1_id}/draft",
        headers={"X-CSRF-Token": fw_csrf},
        json={"version_lock": 1, "answers": valid_v1_answers},
    )
    assert stale.status_code == 409

    # Resume draft returns saved answers
    resumed = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": a1["id"], "visit_number": 1},
    )
    assert resumed.status_code == 200 and len(resumed.json()["answers"]) == 7

    # Idempotent submission with Idempotency-Key
    idem_key = f"idem-v1-{uuid4()}"
    sub1 = api_client.post(
        f"/api/v1/visits/{v1_id}/submit",
        headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": idem_key},
        json={"version_lock": 2},
    )
    assert sub1.status_code == 200
    sub1_replay = api_client.post(
        f"/api/v1/visits/{v1_id}/submit",
        headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": idem_key},
        json={"version_lock": 2},
    )
    assert sub1_replay.status_code == 200
    assert sub1_replay.json()["visit_id"] == sub1.json()["visit_id"]

    # 4c. Complete remaining 11 assignments while sv1_id is active (total 12 households:
    #     11 choosing drinking_water first + roads_transportation second,
    #     1 choosing healthcare first + electricity second -> triggers N=10 suppression on small cells!)
    for idx, asgn in enumerate(assignments[2:], start=2):
        assert (
            api_client.post(
                "/api/v1/consent/record",
                headers={"X-CSRF-Token": fw_csrf},
                json={
                    "assignment_id": asgn["id"],
                    "consent_version_id": consent_version_id,
                    "outcome": "granted",
                },
            ).status_code
            == 201
        )
        vs1 = api_client.post(
            "/api/v1/visits/start",
            headers={"X-CSRF-Token": fw_csrf},
            json={"assignment_id": asgn["id"], "visit_number": 1, "survey_version_id": sv1_id},
        )
        assert vs1.status_code == 200
        if idx == 12:
            v1_ans = [
                {"question_id": q1_id, "option_ids": [q1_opts["healthcare"]]},
                {"question_id": q2a_id, "option_ids": [q2a_opts["healthcare"]]},
                {"question_id": q2b_id, "option_ids": [q2b_opts["electricity"]]},
                {"question_id": q3_id, "text_value": "Ramesh Naik - 9822000001"},
                {"question_id": q4_id, "text_value": "Sunita Sawant - 9822000002"},
                {"question_id": q5_id, "option_ids": [q5_opts["with_government"]]},
                {"question_id": q6_id, "option_ids": [q6_opts["green"]]},
            ]
        else:
            v1_ans = valid_v1_answers
        assert (
            api_client.post(
                f"/api/v1/visits/{vs1.json()['id']}/submit",
                headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": f"idem-v1-{idx}-{uuid4()}"},
                json={"version_lock": vs1.json()["version_lock"], "answers": v1_ans},
            ).status_code
            == 200
        )

    # Clone & publish v2; single-visit v1 assignment a1 rejects Visit 2 (409 VISIT_2_NOT_APPLICABLE)
    res_csrf = _login(api_client, res_email)
    v2_clone = api_client.post(
        f"/api/v1/questionnaires/{sv1_id}/clone",
        headers={"X-CSRF-Token": res_csrf},
    )
    assert v2_clone.status_code == 201
    sv2_id = v2_clone.json()["id"]
    assert (
        api_client.post(
            f"/api/v1/questionnaires/{sv2_id}/publish",
            headers={"X-CSRF-Token": res_csrf},
        ).status_code
        == 200
    )

    fw_csrf = _login(api_client, fw_email)
    v2_start = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": a1["id"], "visit_number": 2},
    )
    assert v2_start.status_code == 409
    assert v2_start.json()["code"] == "VISIT_2_NOT_APPLICABLE"

    # Confirm Surveyor restricted access: denied from Intelligence & Reporting (403)
    assert api_client.get("/api/v1/intelligence/community-issues").status_code == 403
    assert (
        api_client.post(
            "/api/v1/reports/export.xlsx",
            headers={"X-CSRF-Token": fw_csrf},
            json={"constituency_id": c1_id},
        ).status_code
        == 403
    )

    # Confirm My Submissions shows Surveyor's own submitted visits
    my_subs = api_client.get("/api/v1/me/submissions?limit=50")
    assert my_subs.status_code == 200
    assert len(my_subs.json()) == 12  # 12 households x 1 visit (single-visit workflow)

    # 5. Researcher authorised aggregate Intelligence & Suppression verification
    res_csrf = _login(api_client, res_email)
    # Cross-constituency geographic scope denial (403)
    assert (
        api_client.get(f"/api/v1/intelligence/community-issues?booth_id={b_other_id}").status_code
        == 403
    )

    issues_res = api_client.get(
        f"/api/v1/intelligence/community-issues?constituency_id={c1_id}&survey_version_id={sv1_id}"
    )
    assert issues_res.status_code == 200, issues_res.text
    issues_body = issues_res.json()
    choice_keys = [
        "major_community_issues",
        "first_priority_issue",
        "second_priority_issue",
        "community_government_sentiment",
        "voter_classification",
    ]
    assert len(issues_body["items"]) == 5
    by_key = {item["question_key"]: item for item in issues_body["items"]}
    assert set(by_key.keys()) == set(choice_keys)

    # Verify source_reference & questionnaire version on all 6 questions
    for q_key, dist in by_key.items():
        assert dist["survey_version_id"] == sv1_id
        assert dist["survey_code"] == inst_code
        assert dist["survey_version_number"] == 1
        assert dist["source_reference"] == f"survey_version:{inst_code}:v1:{q_key}"
        assert dist["total_responses"] == 12
        assert dist["total_suppressed"] is False

    # Verify primary & complementary suppression on first_priority_issue (11 drinking_water, 1 healthcare)
    first_pri = {c["category_code"]: c for c in by_key["first_priority_issue"]["categories"]}
    assert first_pri["healthcare"]["suppressed"] is True
    assert first_pri["healthcare"]["count"] is None
    assert first_pri["healthcare"]["share"] is None
    # Complementary suppression protects the 1-count cell from being deduced via (12 - 11 = 1)
    assert first_pri["drinking_water"]["suppressed"] is True
    assert first_pri["drinking_water"]["count"] is None

    # Verify unsuppressed visible counts on Visit 2 single_choice question (12/12 on selected category, 0 on others)
    gov_sent = {
        c["category_code"]: c for c in by_key["community_government_sentiment"]["categories"]
    }
    assert gov_sent["with_government"]["suppressed"] is False
    assert gov_sent["with_government"]["count"] == 12
    assert gov_sent["against_government"]["suppressed"] is False
    assert gov_sent["against_government"]["count"] == 0

    # 6. Verify XLSX Report Export includes all 6 questions with Source Reference column
    exp_res = api_client.post(
        "/api/v1/reports/export.xlsx",
        headers={"X-CSRF-Token": res_csrf},
        json={"constituency_id": c1_id},
    )
    assert exp_res.status_code == 200, exp_res.text
    wb = load_workbook(BytesIO(exp_res.content))
    ws_ci = wb["Community Issues"]
    assert ws_ci["I4"].value == "Source Reference"
    ci_keys = {ws_ci.cell(row=r, column=2).value for r in range(5, ws_ci.max_row + 1)}
    assert set(choice_keys).issubset(ci_keys)

    # Double-check zero responses exist for the declined household
    declined_resp_count = len(
        list(
            db_session.scalars(
                select(Response)
                .join(Visit, Visit.id == Response.visit_id)
                .where(Visit.assignment_id == declined_a["id"])
            )
        )
    )
    assert declined_resp_count == 0
