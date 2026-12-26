from datetime import UTC, date, datetime
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import ROLE_ADMIN, ROLE_CANDIDATE
from mapu_api.modules.assignments.provision_field_team import (
    SurveyorSpec,
    provision_first_field_deployment,
)
from mapu_api.modules.consent.models import ConsentVersion
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)
from mapu_api.modules.questionnaires.models import Question, SurveyVersion


def _login(client: TestClient, identifier: str, password: str) -> dict:
    resp = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_first_field_deployment_username_login_provisioning_and_e2e(
    api_client: TestClient, db_session: Session, tmp_path
):
    client = api_client
    db = db_session
    mandrem = db.scalar(select(Constituency).where(Constituency.code == "AC-01-MANDREM"))
    if mandrem is None:
        mandrem = Constituency(code="AC-01-MANDREM", name="Mandrem", status="active")
        db.add(mandrem)
        db.flush()
    for booth_code in ("AC01-037", "AC01-038"):
        booth = db.scalar(
            select(Booth).where(
                Booth.code == booth_code,
                Booth.constituency_id == mandrem.id,
            )
        )
        if booth is None:
            db.add(
                Booth(
                    constituency_id=mandrem.id,
                    code=booth_code,
                    display_name=f"Synthetic Field Booth {booth_code}",
                    status="active",
                )
            )
            db.flush()
    if db.scalar(select(ConsentVersion).where(ConsentVersion.is_active.is_(True))) is None:
        db.add(
            ConsentVersion(
                version=f"v1.0-field-{uuid4().hex[:6]}",
                title="Voluntary Consent",
                notice_text="Participation is voluntary.",
                is_active=True,
            )
        )
        db.flush()

    # Create isolated admin & candidate for this rollbackable test
    admin = User(
        email="field-admin-test@mapu.synthetic.invalid",
        display_name="Field Test Admin",
        password_hash=hash_password("AdminTest!2026#99"),
        status="active",
    )
    cand = User(
        email="field-cand-test@mapu.synthetic.invalid",
        display_name="Field Test Candidate",
        password_hash=hash_password("CandTest!2026#99"),
        status="active",
    )
    db.add_all([admin, cand])
    db.flush()
    db.add_all(
        [
            UserRole(user_id=admin.id, role_code=ROLE_ADMIN),
            UserRole(user_id=cand.id, role_code=ROLE_CANDIDATE),
            UserGeographicScope(user_id=admin.id, constituency_id=mandrem.id),
            UserGeographicScope(user_id=cand.id, constituency_id=mandrem.id),
        ]
    )
    db.flush()

    field_survey = SurveyVersion(
        code=f"FIELD-{uuid4().hex[:6].upper()}",
        version_number=1,
        title="Synthetic Field Deployment Survey",
        status="published",
        created_by=admin.id,
        published_at=datetime.now(UTC),
    )
    db.add(field_survey)
    db.flush()
    db.add(
        Question(
            survey_version_id=field_survey.id,
            question_key="field_check",
            prompt_text="Synthetic field check",
            question_type="short_structured",
            visit_stage="visit_1",
            display_order=1,
            is_required=True,
            validation_rules={"max_length": 200},
        )
    )
    db.flush()

    synthetic_surveyors = (
        SurveyorSpec("Aditya Gaikwad", "9990000001", "AC01-037"),
        SurveyorSpec("Krushna Paralkar", "9990000002", "AC01-037"),
        SurveyorSpec("Ankur Gaikwad", "9990000003", "AC01-038"),
        SurveyorSpec("Avinash Baliram Gaikwad", "9990000004", "AC01-038"),
    )
    handoff_file = tmp_path / "handoff.json"
    summary1 = provision_first_field_deployment(
        db,
        surveyors=synthetic_surveyors,
        actor_user_id=admin.id,
        assignment_date=date(2026, 12, 24),
        handoff_file=handoff_file,
    )
    assert summary1["new_credentials_written"] == 4
    assert len(summary1["accounts"]) == 4
    assert len(summary1["assignments"]) == 4
    assert handoff_file.exists()

    # Rerun must be idempotent (0 new credentials, 0 duplicate rows)
    summary2 = provision_first_field_deployment(
        db,
        surveyors=synthetic_surveyors,
        actor_user_id=admin.id,
        assignment_date=date(2026, 12, 24),
        handoff_file=handoff_file,
    )
    assert summary2["new_credentials_written"] == 0
    assert [a["user_id"] for a in summary1["accounts"]] == [
        a["user_id"] for a in summary2["accounts"]
    ]
    assert [a["assignment_id"] for a in summary1["assignments"]] == [
        a["assignment_id"] for a in summary2["assignments"]
    ]

    # Verify Admin sees contact_phone, while Candidate/Surveyor do not
    _login(client, "field-admin-test@mapu.synthetic.invalid", "AdminTest!2026#99")
    users_resp = client.get("/api/v1/users?limit=100")
    assert users_resp.status_code == 200
    items_by_name = {u["display_name"]: u for u in users_resp.json()["items"]}
    assert items_by_name["Aditya Gaikwad"]["contact_phone"] == "9990000001"
    assert items_by_name["Krushna Paralkar"]["contact_phone"] == "9990000002"
    assert items_by_name["Ankur Gaikwad"]["contact_phone"] == "9990000003"
    assert items_by_name["Avinash Baliram Gaikwad"]["contact_phone"] == "9990000004"

    # Candidate cannot read users or daily assignments
    _login(client, "field-cand-test@mapu.synthetic.invalid", "CandTest!2026#99")
    assert client.get("/api/v1/users").status_code == 403
    assert client.get("/api/v1/assignments/daily?assignment_date=2026-12-24").status_code == 403

    # Test each of the 4 surveyors: case-insensitive + whitespace-normalized login,
    # mandatory password change, and booth-only visibility
    expected_booths = {
        "Aditya Gaikwad": ("AC01-037", "9990000001"),
        "Krushna Paralkar": ("AC01-037", "9990000002"),
        "Ankur Gaikwad": ("AC01-038", "9990000003"),
        "Avinash Baliram Gaikwad": ("AC01-038", "9990000004"),
    }

    for name, (expected_booth, initial_pw) in expected_booths.items():
        # Test case-insensitive & extra-whitespace login
        messy_id = f"  {name.lower().replace(' ', '   ')}  "
        login_data = _login(client, messy_id, initial_pw)
        assert login_data["user"]["must_change_password"] is True
        assert login_data["user"]["roles"] == ["FIELD_WORKER"]

        # Change temporary password
        csrf = client.cookies.get("mapu_csrf", "")
        new_pw = f"Changed!{expected_booth}#2026"
        cp = client.post(
            "/api/v1/auth/change-password",
            headers={"X-CSRF-Token": csrf},
            json={"current_password": initial_pw, "new_password": new_pw},
        )
        assert cp.status_code == 200, cp.text

        # Verify session now has must_change_password == False
        sess = client.get("/api/v1/auth/session")
        assert sess.status_code == 200
        assert sess.json()["user"]["must_change_password"] is False

        # Verify surveyor sees ONLY their assigned booth
        booths_resp = client.get("/api/v1/me/booths")
        assert booths_resp.status_code == 200
        booth_codes = [b["booth_code"] for b in booths_resp.json()]
        assert booth_codes == [expected_booth]

        daily_resp = client.get("/api/v1/me/daily-assignments")
        assert daily_resp.status_code == 200
        daily_items = daily_resp.json()
        assert len(daily_items) == 1
        assert daily_items[0]["booth_code"] == expected_booth
        assert daily_items[0]["assignment_date"] == "2026-12-24"
        assert daily_items[0]["status"] == "assigned"

        # Accept -> Start daily assignment
        csrf = client.cookies.get("mapu_csrf", "")
        acc = client.post(
            f"/api/v1/me/daily-assignments/{daily_items[0]['id']}/accept",
            headers={"X-CSRF-Token": csrf},
        )
        assert acc.status_code == 200
        assert acc.json()["status"] == "accepted"

        started = client.post(
            f"/api/v1/me/daily-assignments/{daily_items[0]['id']}/start",
            headers={"X-CSRF-Token": csrf},
        )
        assert started.status_code == 200
        asg_id = started.json()["id"]

        # Consent -> Visit start -> Save draft -> Submit (with idempotent retry)
        cv = db.scalar(select(ConsentVersion).where(ConsentVersion.is_active.is_(True)))
        assert cv is not None
        con_resp = client.post(
            "/api/v1/consent/record",
            headers={"X-CSRF-Token": csrf},
            json={
                "assignment_id": asg_id,
                "consent_version_id": str(cv.id),
                "outcome": "granted",
            },
        )
        assert con_resp.status_code == 201, con_resp.text

        v_resp = client.post(
            "/api/v1/visits/start",
            headers={"X-CSRF-Token": csrf},
            json={"assignment_id": asg_id, "visit_number": 1},
        )
        assert v_resp.status_code == 200
        visit = v_resp.json()

        q_resp = client.get(f"/api/v1/questionnaires/{visit['survey_version_id']}")
        assert q_resp.status_code == 200
        questions = q_resp.json()["questions"]

        answers = []
        for q in questions:
            if q["question_type"] in ("single_choice", "multiple_choice"):
                opt_idx = (
                    1
                    if q["question_key"] == "second_priority_issue" and len(q["options"]) > 1
                    else 0
                )
                answers.append(
                    {"question_id": q["id"], "option_ids": [q["options"][opt_idx]["id"]]}
                )
            elif q["question_type"] == "short_structured":
                answers.append(
                    {
                        "question_id": q["id"],
                        "text_value": f"Synthetic field check for {expected_booth}",
                    }
                )
            elif q["question_type"] == "yes_no":
                answers.append({"question_id": q["id"], "yes_no_value": True})

        draft = client.put(
            f"/api/v1/visits/{visit['id']}/draft",
            headers={"X-CSRF-Token": csrf},
            json={"version_lock": visit["version_lock"], "answers": answers[:1]},
        )
        assert draft.status_code == 200
        v_lock = draft.json()["version_lock"]

        idem_key = f"idem-{name.replace(' ', '-')}-20261224"
        sub1 = client.post(
            f"/api/v1/visits/{visit['id']}/submit",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": idem_key},
            json={"version_lock": v_lock, "answers": answers},
        )
        assert sub1.status_code == 200, sub1.text

        # Retry same idempotency key -> no duplicate
        sub2 = client.post(
            f"/api/v1/visits/{visit['id']}/submit",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": idem_key},
            json={"version_lock": v_lock, "answers": answers},
        )
        assert sub2.status_code == 200
        assert sub2.json()["visit_id"] == sub1.json()["visit_id"]

        # Verify daily assignment transitioned to completed
        daily_after = client.get("/api/v1/me/daily-assignments").json()
        assert daily_after[0]["status"] == "completed"

    # Admin sees all 4 completed assignments for 2026-12-24
    _login(client, "field-admin-test@mapu.synthetic.invalid", "AdminTest!2026#99")
    admin_daily = client.get("/api/v1/assignments/daily?assignment_date=2026-12-24")
    assert admin_daily.status_code == 200
    assert len(admin_daily.json()["assignments"]) == 4
    assert all(a["status"] == "completed" for a in admin_daily.json()["assignments"])
