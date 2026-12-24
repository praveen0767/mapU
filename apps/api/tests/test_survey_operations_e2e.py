"""End-to-end PostgreSQL tests for Survey-to-Admin Operations delivery.

Covers:
- Empty operational dataset state (never 0/0 as percentage)
- Published questionnaire loading and consent acceptance / refusal
- Refusal creates zero visits/responses and blocks visit creation
- Invalid submission (missing required answers, duplicate priority)
- Draft save, resume, Visit 1 & Visit 2 final submission, idempotent retry, duplicate rejection
- Admin Survey Operations overview, backend filters, submission registry, detail drawer, audit history
- RBAC & geographic scope enforcement (unauthenticated 401, FIELD_WORKER/RESEARCHER 403,
  wrong-scope COORDINATOR isolation, AUDITOR read-only access)
"""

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
from mapu_api.modules.organisation.models import User, UserRole
from mapu_api.modules.surveys.models import Response, Visit

pytestmark = pytest.mark.integration

TEST_PASSWORD = "Synthetic!Password#2026"


def _create_admin(db: Session) -> User:
    admin = User(
        email=f"syn-ops-admin-{uuid4()}@example.invalid",
        display_name="Synthetic Ops Admin",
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
    email = f"syn-ops-{role.lower()}-{uuid4().hex[:8]}@example.invalid"
    u = client.post(
        "/api/v1/users",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "email": email,
            "display_name": f"Synthetic {role}",
            "password": TEST_PASSWORD,
            "status": "active",
        },
    )
    assert u.status_code == 201, u.text
    uid = u.json()["id"]
    role_res = client.post(
        f"/api/v1/users/{uid}/roles",
        headers={"X-CSRF-Token": admin_csrf},
        json={"role_code": role},
    )
    assert role_res.status_code == 201, role_res.text
    sc = client.post(
        f"/api/v1/users/{uid}/scopes",
        headers={"X-CSRF-Token": admin_csrf},
        json={"constituency_id": constituency_id, "booth_id": booth_id},
    )
    assert sc.status_code == 201, sc.text
    return uid, email


def _option_lookup(sv_detail: dict) -> dict[str, tuple[str, dict[str, str]]]:
    return {
        q["question_key"]: (q["id"], {o["option_code"]: o["id"] for o in q["options"]})
        for q in sv_detail["questions"]
    }


def test_survey_to_admin_operations_e2e_workflow_and_security(
    db_session: Session,
    api_client: TestClient,
) -> None:
    # 0. Unauthenticated session rejected
    assert api_client.get("/api/v1/operations/summary").status_code == 401
    assert api_client.get("/api/v1/operations/submissions").status_code == 401

    admin = _create_admin(db_session)
    admin_csrf = _login(api_client, admin.email)

    # 1. Setup two distinct synthetic constituencies & booths for scope isolation
    c1 = api_client.post(
        "/api/v1/constituencies",
        headers={"X-CSRF-Token": admin_csrf},
        json={"code": f"AC-OPS-A-{uuid4().hex[:5].upper()}", "name": "Ops Constituency A"},
    ).json()
    c2 = api_client.post(
        "/api/v1/constituencies",
        headers={"X-CSRF-Token": admin_csrf},
        json={"code": f"AC-OPS-B-{uuid4().hex[:5].upper()}", "name": "Ops Constituency B"},
    ).json()
    b1 = api_client.post(
        "/api/v1/booths",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "constituency_id": c1["id"],
            "code": f"OPS-B1-{uuid4().hex[:4].upper()}",
            "display_name": "Ops Booth One",
        },
    ).json()
    b2 = api_client.post(
        "/api/v1/booths",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "constituency_id": c2["id"],
            "code": f"OPS-B2-{uuid4().hex[:4].upper()}",
            "display_name": "Ops Booth Two",
        },
    ).json()

    # Empty operational dataset check on Constituency A: never 0/0 as percentage
    empty_sum = api_client.get(
        f"/api/v1/operations/summary?constituency_id={c1['id']}",
    )
    assert empty_sum.status_code == 200, empty_sum.text
    empty_data = empty_sum.json()
    assert empty_data["total_assigned_visits"] == 0
    assert empty_data["visit_1_completion_pct"] is None
    assert empty_data["visit_2_completion_pct"] is None
    assert empty_data["consent_acceptance_pct"] is None

    # Create role accounts
    fw_id, fw_email = _create_scoped_user(
        api_client, admin_csrf, role=ROLE_FIELD_WORKER, constituency_id=c1["id"], booth_id=b1["id"]
    )
    _, coord_a_email = _create_scoped_user(
        api_client, admin_csrf, role=ROLE_COORDINATOR, constituency_id=c1["id"], booth_id=b1["id"]
    )
    _, coord_b_email = _create_scoped_user(
        api_client, admin_csrf, role=ROLE_COORDINATOR, constituency_id=c2["id"], booth_id=b2["id"]
    )
    _, researcher_email = _create_scoped_user(
        api_client, admin_csrf, role=ROLE_RESEARCHER, constituency_id=c1["id"]
    )
    _, auditor_email = _create_scoped_user(
        api_client, admin_csrf, role=ROLE_AUDITOR, constituency_id=c1["id"]
    )

    # 2. Create and publish an approved questionnaire version from Mandrem template
    tmpl = api_client.get("/api/v1/questionnaires/templates/mandrem-community-research").json()
    tmpl["code"] = f"OPS-SURV-{uuid4().hex[:6].upper()}"
    draft = api_client.post(
        "/api/v1/questionnaires",
        headers={"X-CSRF-Token": admin_csrf},
        json=tmpl,
    )
    assert draft.status_code == 201, draft.text
    sv_id = draft.json()["id"]
    assert (
        api_client.post(
            f"/api/v1/questionnaires/{sv_id}/submit-review",
            headers={"X-CSRF-Token": admin_csrf},
        ).status_code
        == 200
    )
    pub = api_client.post(
        f"/api/v1/questionnaires/{sv_id}/publish",
        headers={"X-CSRF-Token": admin_csrf},
    )
    assert pub.status_code == 200, pub.text
    sv_detail = pub.json()
    q_lookup = _option_lookup(sv_detail)

    # 3. Generate 2 synthetic household references and assign both to FIELD_WORKER
    refs = api_client.post(
        "/api/v1/references",
        headers={"X-CSRF-Token": admin_csrf},
        json={"booth_id": b1["id"], "count": 2, "is_synthetic": True},
    )
    assert refs.status_code == 201, refs.text
    ref_accepted, ref_declined = refs.json()[0], refs.json()[1]

    asg_accept = api_client.post(
        "/api/v1/assignments",
        headers={"X-CSRF-Token": admin_csrf},
        json={"household_reference_id": ref_accepted["id"], "field_worker_id": fw_id},
    ).json()
    asg_decline = api_client.post(
        "/api/v1/assignments",
        headers={"X-CSRF-Token": admin_csrf},
        json={"household_reference_id": ref_declined["id"], "field_worker_id": fw_id},
    ).json()

    _logout(api_client, admin_csrf)

    # 4. Field Worker workflow
    fw_csrf = _login(api_client, fw_email)

    # FIELD_WORKER denied Admin Survey Operations
    assert api_client.get("/api/v1/operations/summary").status_code == 403
    assert api_client.get("/api/v1/operations/submissions").status_code == 403

    active_consent = api_client.get("/api/v1/consent/active").json()
    active_q = api_client.get("/api/v1/questionnaires/active")
    assert active_q.status_code == 200

    # 4a. Consent REFUSAL test: must create zero visits/responses and block start
    dec_res = api_client.post(
        "/api/v1/consent/record",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "assignment_id": asg_decline["id"],
            "consent_version_id": active_consent["id"],
            "outcome": "declined",
        },
    )
    assert dec_res.status_code == 201, dec_res.text
    blocked_start = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "assignment_id": asg_decline["id"],
            "visit_number": 1,
            "survey_version_id": sv_id,
        },
    )
    assert blocked_start.status_code == 409
    assert db_session.scalar(select(Visit).where(Visit.assignment_id == asg_decline["id"])) is None

    # 4b. Consent GRANTED + Visit 1 draft + invalid submissions + valid submission + idempotency
    grant_res = api_client.post(
        "/api/v1/consent/record",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "assignment_id": asg_accept["id"],
            "consent_version_id": active_consent["id"],
            "outcome": "granted",
        },
    )
    assert grant_res.status_code == 201

    v1 = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "assignment_id": asg_accept["id"],
            "visit_number": 1,
            "survey_version_id": sv_id,
        },
    )
    assert v1.status_code == 200, v1.text
    v1_id = v1.json()["id"]
    v1_lock = v1.json()["version_lock"]

    q_major_id, q_major_opts = q_lookup["major_community_issues"]
    q_first_id, q_first_opts = q_lookup["first_priority_issue"]
    q_second_id, q_second_opts = q_lookup["second_priority_issue"]
    q_node_id, _ = q_lookup["node_influencers"]
    q_pol_id, _ = q_lookup["political_active_people"]
    q_gov_id, q_gov_opts = q_lookup["community_government_sentiment"]
    q_cls_id, q_cls_opts = q_lookup["voter_classification"]

    # Every configured response row is saved as NULL when the field is left blank.
    blank_draft = api_client.put(
        f"/api/v1/visits/{v1_id}/draft",
        headers={"X-CSRF-Token": fw_csrf},
        json={"version_lock": v1_lock, "answers": []},
    )
    assert blank_draft.status_code == 200, blank_draft.text
    blank_answers = blank_draft.json()["answers"]
    assert len(blank_answers) == len(q_lookup)
    assert all(
        answer["text_value"] is None
        and answer["numeric_value"] is None
        and answer["yes_no_value"] is None
        and answer["option_ids"] == []
        for answer in blank_answers
    )
    v1_lock = blank_draft.json()["version_lock"]

    # Invalid submission: duplicate first & second priority
    dup_prio = api_client.post(
        f"/api/v1/visits/{v1_id}/submit",
        headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": str(uuid4())},
        json={
            "version_lock": v1_lock,
            "answers": [
                {"question_id": q_major_id, "option_ids": [q_major_opts["drinking_water"]]},
                {"question_id": q_first_id, "option_ids": [q_first_opts["drinking_water"]]},
                {"question_id": q_second_id, "option_ids": [q_second_opts["drinking_water"]]},
            ],
        },
    )
    assert dup_prio.status_code == 422
    assert dup_prio.json()["code"] == "DUPLICATE_PRIORITY_CHOICE"

    # Save draft & resume (all 7 single-visit questions)
    v1_answers = [
        {
            "question_id": q_major_id,
            "option_ids": [q_major_opts["drinking_water"], q_major_opts["roads_transportation"]],
        },
        {"question_id": q_first_id, "option_ids": [q_first_opts["drinking_water"]]},
        {"question_id": q_second_id, "option_ids": [q_second_opts["roads_transportation"]]},
        {"question_id": q_node_id, "text_value": "Ramesh Naik - 9822000001"},
        {"question_id": q_pol_id, "text_value": "Sunita Sawant - 9822000002"},
        {"question_id": q_gov_id, "option_ids": [q_gov_opts["with_government"]]},
        {"question_id": q_cls_id, "option_ids": [q_cls_opts["green"]]},
    ]
    draft_save = api_client.put(
        f"/api/v1/visits/{v1_id}/draft",
        headers={"X-CSRF-Token": fw_csrf},
        json={"version_lock": v1_lock, "answers": v1_answers},
    )
    assert draft_save.status_code == 200, draft_save.text
    v1_lock = draft_save.json()["version_lock"]

    # Final Visit 1 submission with Idempotency-Key
    idem_v1 = str(uuid4())
    v1_submit = api_client.post(
        f"/api/v1/visits/{v1_id}/submit",
        headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": idem_v1},
        json={"version_lock": v1_lock, "answers": v1_answers},
    )
    assert v1_submit.status_code == 200, v1_submit.text
    assert v1_submit.json()["status"] == "submitted"

    # Idempotent retry with SAME key succeeds without creating duplicates
    v1_retry = api_client.post(
        f"/api/v1/visits/{v1_id}/submit",
        headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": idem_v1},
        json={"version_lock": v1_lock, "answers": v1_answers},
    )
    assert v1_retry.status_code == 200
    assert v1_retry.json()["visit_id"] == v1_id

    # Duplicate submission with DIFFERENT key rejected 409
    v1_dup = api_client.post(
        f"/api/v1/visits/{v1_id}/submit",
        headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": str(uuid4())},
        json={"version_lock": v1_lock, "answers": v1_answers},
    )
    assert v1_dup.status_code == 409
    assert v1_dup.json()["code"] == "DUPLICATE_SUBMISSION"

    # Visit 2 is not applicable for single-visit workflow
    v2 = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={"assignment_id": asg_accept["id"], "visit_number": 2},
    )
    assert v2.status_code == 409

    # Confirm PostgreSQL persistence directly
    db_session.expire_all()
    persisted_v1 = db_session.get(Visit, v1_id)
    assert persisted_v1 is not None and persisted_v1.status == "submitted"
    persisted_resp_count = len(
        list(db_session.scalars(select(Response).where(Response.visit_id == v1_id)))
    )
    assert persisted_resp_count == 7

    _logout(api_client, fw_csrf)

    # 5. Admin Survey Operations verification (metrics, registry, filters, detail drawer, audit)
    admin_csrf = _login(api_client, admin.email)
    ops_sum = api_client.get(
        f"/api/v1/operations/summary?constituency_id={c1['id']}&survey_version_id={sv_id}"
    )
    assert ops_sum.status_code == 200, ops_sum.text
    sd = ops_sum.json()
    assert sd["total_assigned_visits"] == 2
    assert sd["completed_assignments"] == 1
    assert sd["declined_assignments"] == 1
    assert sd["submitted_visits"] == 1
    assert sd["visit_1_submitted"] == 1
    assert sd["visit_2_submitted"] == 0
    assert sd["visit_1_completion_pct"] == 50.0
    assert sd["visit_2_completion_pct"] == 0.0
    assert sd["submitted_responses"] == 7
    assert sd["consent_granted"] == 1
    assert sd["consent_declined"] == 1
    assert sd["consent_acceptance_pct"] == 50.0
    assert sd["synthetic_submissions_count"] == 1

    # Filtered submission registry search by reference_code & visit_stage=1
    reg = api_client.get(
        f"/api/v1/operations/submissions?constituency_id={c1['id']}&visit_stage=1&q={ref_accepted['reference_code']}"
    )
    assert reg.status_code == 200, reg.text
    reg_data = reg.json()
    assert reg_data["total"] == 1
    assert reg_data["items"][0]["visit_id"] == v1_id
    assert reg_data["items"][0]["reference_code"] == ref_accepted["reference_code"]
    assert reg_data["items"][0]["is_synthetic"] is True

    # Submission detail drawer payload + structured answers + audit trail
    det = api_client.get(f"/api/v1/operations/submissions/{v1_id}")
    assert det.status_code == 200, det.text
    dd = det.json()
    assert dd["visit_id"] == v1_id
    assert dd["survey_version_id"] == sv_id
    assert dd["validation_status"] == "valid_complete"
    assert dd["consent_outcome"] == "granted"
    assert dd["idempotency_key_present"] is True
    ans_by_key = {a["question_key"]: a["selected_option_labels"] for a in dd["answers"]}
    assert "Drinking water" in ans_by_key["major_community_issues"]
    assert ans_by_key["first_priority_issue"] == ["Drinking water"]
    assert ans_by_key["second_priority_issue"] == ["Roads and transportation"]
    audit_actions = [ev["action"] for ev in dd["audit_history"]]
    assert "consent.granted" in audit_actions
    assert "visit_1.started" in audit_actions
    assert "visit_1.draft_saved" in audit_actions
    assert "visit_1.submitted" in audit_actions
    _logout(api_client, admin_csrf)

    # 6. Role & geographic scope isolation matrix
    # RESEARCHER denied 403
    res_csrf = _login(api_client, researcher_email)
    assert api_client.get("/api/v1/operations/summary").status_code == 403
    _logout(api_client, res_csrf)

    # COORDINATOR in scope A sees submission
    ca_csrf = _login(api_client, coord_a_email)
    assert api_client.get(f"/api/v1/operations/submissions/{v1_id}").status_code == 200
    _logout(api_client, ca_csrf)

    # COORDINATOR in scope B cannot see Constituency A submission (0 rows, 404 detail)
    cb_csrf = _login(api_client, coord_b_email)
    cb_list = api_client.get(f"/api/v1/operations/submissions?constituency_id={c1['id']}")
    assert cb_list.status_code == 200
    assert cb_list.json()["total"] == 0
    assert api_client.get(f"/api/v1/operations/submissions/{v1_id}").status_code == 404
    _logout(api_client, cb_csrf)

    # AUDITOR in scope A has read-only access
    aud_csrf = _login(api_client, auditor_email)
    assert api_client.get("/api/v1/operations/summary").status_code == 200
    assert api_client.get(f"/api/v1/operations/submissions/{v1_id}").status_code == 200
    _logout(api_client, aud_csrf)

    # 7. Booth-based anonymous multi-interview workflow (/me/booths + /me/interviews)
    fw_csrf = _login(api_client, fw_email)
    my_booths = api_client.get("/api/v1/me/booths")
    assert my_booths.status_code == 200, my_booths.text
    booth_items = my_booths.json()
    assert len(booth_items) == 1
    assert booth_items[0]["booth_id"] == b1["id"]

    # Out-of-scope booth rejected 403
    bad_interview = api_client.post(
        "/api/v1/me/interviews",
        headers={"X-CSRF-Token": fw_csrf},
        json={"booth_id": b2["id"], "is_synthetic": True},
    )
    assert bad_interview.status_code == 403

    # Start TWO independent anonymous interviews at the same booth b1
    int1 = api_client.post(
        "/api/v1/me/interviews",
        headers={"X-CSRF-Token": fw_csrf},
        json={"booth_id": b1["id"], "is_synthetic": True},
    )
    int2 = api_client.post(
        "/api/v1/me/interviews",
        headers={"X-CSRF-Token": fw_csrf},
        json={"booth_id": b1["id"], "is_synthetic": True},
    )
    assert int1.status_code == 201 and int2.status_code == 201
    i1_data, i2_data = int1.json(), int2.json()
    assert i1_data["reference_code"].startswith("ANON-")
    assert i2_data["reference_code"].startswith("ANON-")
    assert i1_data["reference_code"] != i2_data["reference_code"]

    # Complete Visit 1 for both anonymous interviews
    for idx_i, asg_obj in enumerate((i1_data, i2_data), start=1):
        assert (
            api_client.post(
                "/api/v1/consent/record",
                headers={"X-CSRF-Token": fw_csrf},
                json={
                    "assignment_id": asg_obj["id"],
                    "consent_version_id": active_consent["id"],
                    "outcome": "granted",
                },
            ).status_code
            == 201
        )
        v_obj = api_client.post(
            "/api/v1/visits/start",
            headers={"X-CSRF-Token": fw_csrf},
            json={
                "assignment_id": asg_obj["id"],
                "visit_number": 1,
                "survey_version_id": sv_id,
            },
        ).json()
        assert (
            api_client.post(
                f"/api/v1/visits/{v_obj['id']}/submit",
                headers={"X-CSRF-Token": fw_csrf, "Idempotency-Key": f"anon-{idx_i}-{uuid4()}"},
                json={"version_lock": v_obj["version_lock"], "answers": v1_answers},
            ).status_code
            == 200
        )

    # 8. Surveyor My Day Dashboard + Editable Draft Deletion + Immutability Guard
    int_draft = api_client.post(
        "/api/v1/me/interviews",
        headers={"X-CSRF-Token": fw_csrf},
        json={"booth_id": b1["id"], "is_synthetic": True},
    ).json()
    assert (
        api_client.post(
            "/api/v1/consent/record",
            headers={"X-CSRF-Token": fw_csrf},
            json={
                "assignment_id": int_draft["id"],
                "consent_version_id": active_consent["id"],
                "outcome": "granted",
            },
        ).status_code
        == 201
    )
    d_visit = api_client.post(
        "/api/v1/visits/start",
        headers={"X-CSRF-Token": fw_csrf},
        json={
            "assignment_id": int_draft["id"],
            "visit_number": 1,
            "survey_version_id": sv_id,
        },
    ).json()

    dash = api_client.get("/api/v1/me/dashboard")
    assert dash.status_code == 200, dash.text
    dash_data = dash.json()
    assert dash_data["assigned_booths_count"] == 1
    assert dash_data["draft_interviews"] == 1
    assert any(d["visit_id"] == d_visit["id"] for d in dash_data["drafts"])

    # Cannot delete a submitted visit (409 VISIT_IMMUTABLE)
    del_sub = api_client.delete(
        f"/api/v1/visits/{v1_id}/draft",
        headers={"X-CSRF-Token": fw_csrf},
    )
    assert del_sub.status_code == 409

    # Can delete an unsubmitted draft (204)
    del_ok = api_client.delete(
        f"/api/v1/visits/{d_visit['id']}/draft",
        headers={"X-CSRF-Token": fw_csrf},
    )
    assert del_ok.status_code == 204
    dash_after = api_client.get("/api/v1/me/dashboard").json()
    assert dash_after["draft_interviews"] == 0
    _logout(api_client, fw_csrf)

    # Admin verifies booth filter + per-booth aggregates updated cleanly
    admin_csrf = _login(api_client, admin.email)
    booth_sum = api_client.get(f"/api/v1/operations/summary?booth_id={b1['id']}").json()
    assert booth_sum["total_assigned_visits"] == 5
    assert booth_sum["submitted_visits"] == 3
    assert len(booth_sum["booth_aggregates"]) == 1
    assert booth_sum["booth_aggregates"][0]["booth_id"] == b1["id"]
    assert booth_sum["booth_aggregates"][0]["submitted_visits"] == 3
    _logout(api_client, admin_csrf)
