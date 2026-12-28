import io
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import (
    ROLE_ADMIN,
    ROLE_CANDIDATE,
    ROLE_FIELD_WORKER,
    ROLE_RESEARCHER,
)
from mapu_api.modules.assignments.planner_service import tomorrow_ist
from mapu_api.modules.consent.models import ConsentVersion
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)
from mapu_api.modules.questionnaires.templates import build_mandrem_v4_revised_template


def _mk_user(
    db: Session, *, role: str, constituency_id, booth_id=None, prefix: str
) -> tuple[User, str]:
    pwd = f"Str0ng!{uuid4().hex[:8]}"
    u = User(
        email=f"{prefix}-{uuid4().hex[:6]}@mapu.synthetic.invalid",
        display_name=f"{prefix} User",
        password_hash=hash_password(pwd),
        status="active",
    )
    db.add(u)
    db.flush()
    db.add(UserRole(user_id=u.id, role_code=role))
    db.add(
        UserGeographicScope(
            user_id=u.id,
            constituency_id=constituency_id,
            booth_id=booth_id,
            granted_by=u.id,
        )
    )
    db.flush()
    return u, pwd


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    csrf = res.cookies.get("mapu_csrf", "")
    return {"X-CSRF-Token": csrf}


def _seed_geo(db: Session) -> tuple[Constituency, Booth]:
    const = db.scalar(select(Constituency).where(Constituency.code == "AC-01-MANDREM"))
    if const is None:
        const = Constituency(
            code=f"AC-{uuid4().hex[:4]}", name="Test Constituency", status="active"
        )
        db.add(const)
        db.flush()
    booth = db.scalar(select(Booth).where(Booth.constituency_id == const.id))
    if booth is None:
        booth = Booth(
            constituency_id=const.id,
            code=f"B-{uuid4().hex[:4]}",
            display_name="Test Booth",
            status="active",
        )
        db.add(booth)
        db.flush()
    return const, booth


def test_candidate_portal_rbacs_and_research_summary_workflow(
    api_client: TestClient, db_session: Session
) -> None:
    const, booth = _seed_geo(db_session)
    admin, admin_pwd = _mk_user(db_session, role=ROLE_ADMIN, constituency_id=const.id, prefix="adm")
    researcher, res_pwd = _mk_user(
        db_session, role=ROLE_RESEARCHER, constituency_id=const.id, prefix="res"
    )
    candidate, cand_pwd = _mk_user(
        db_session, role=ROLE_CANDIDATE, constituency_id=const.id, prefix="cand"
    )
    outside_const = Constituency(
        code=f"AC-OUT-{uuid4().hex[:4].upper()}",
        name="Outside Scope Constituency",
        status="active",
    )
    db_session.add(outside_const)
    db_session.flush()
    outside_booth = Booth(
        constituency_id=outside_const.id,
        code=f"B-OUT-{uuid4().hex[:4].upper()}",
        display_name="Outside Scope Booth",
        status="active",
    )
    db_session.add(outside_booth)
    db_session.flush()

    # 1. Researcher creates draft & submits for review
    res_headers = _login(api_client, researcher.email, res_pwd)
    create_r = api_client.post(
        "/api/v1/research-summaries",
        headers=res_headers,
        json={
            "title": "Mandrem Water & Road Delivery Review",
            "constituency_id": str(const.id),
            "geographic_scope": "AC-01 Mandrem",
            "reporting_period": "Dec 2026",
            "findings": "Drinking water supply gaps documented in northern wards.",
            "methodology": "Aggregate booth observations from single-visit field notes.",
            "source_references": "CEO Goa AC-01 Booth Registry 2026",
            "preparation_date": "2026-12-22",
        },
    )
    assert create_r.status_code == 201, create_r.text
    summary_id = create_r.json()["id"]
    assert create_r.json()["status"] == "draft"

    # Candidate cannot see draft or access authoring endpoints
    _login(api_client, candidate.email, cand_pwd)
    assert api_client.get("/api/v1/research-summaries").status_code == 403
    pub_list = api_client.get("/api/v1/research-summaries/published")
    assert pub_list.status_code == 200
    assert all(item["id"] != summary_id for item in pub_list.json())

    # Candidate is denied admin, assignment, GAPPA, report, and raw survey endpoints
    assert api_client.get("/api/v1/users").status_code == 403
    assert api_client.get("/api/v1/assignments/daily").status_code == 403
    assert api_client.get("/api/v1/gappa/status").status_code == 403
    assert api_client.get("/api/v1/reports/drive-status").status_code == 403
    assert api_client.get("/api/v1/reports/preview").status_code == 403
    assert api_client.get(f"/api/v1/reports/booths/{booth.id}/family-surveys").status_code == 403
    assert api_client.get("/api/v1/reports/family-surveys/export").status_code == 403
    assert api_client.get("/api/v1/reports/daily-survey-export").status_code == 403
    assert api_client.get("/api/v1/me/family-surveys").status_code == 403
    assert api_client.get("/api/v1/me/submissions").status_code == 403
    assert api_client.get("/api/v1/visits/00000000-0000-0000-0000-000000000000").status_code == 403

    # Candidate CAN access geospatial booths (including voter summary), colour-grading
    # aggregates, the scoped booth voter roster, and the scoped cadre directory
    geo_booths = api_client.get(f"/api/v1/geospatial/constituencies/{const.id}/booths")
    assert geo_booths.status_code == 200
    geo_body = geo_booths.json()
    assert len(geo_body["booths"]) >= 1
    for b in geo_body["booths"]:
        assert b["voter_summary"] is not None
    assert (
        api_client.get(f"/api/v1/geospatial/constituencies/{const.id}/operational").status_code
        == 200
    )
    assert (
        api_client.get(f"/api/v1/geospatial/constituencies/{const.id}/quality").status_code == 200
    )
    geo_layers = api_client.get(f"/api/v1/geospatial/constituencies/{const.id}/layers")
    assert geo_layers.status_code == 200
    assert "cadre_locations" in {layer["layer_id"] for layer in geo_layers.json()["layers"]}
    geo_cadres = api_client.get(f"/api/v1/geospatial/constituencies/{const.id}/cadres")
    assert geo_cadres.status_code == 200, geo_cadres.text
    assert geo_cadres.json()["constituency_id"] == str(const.id)
    voters = api_client.get(f"/api/v1/geospatial/booths/{booth.id}/voters", params={"limit": 5})
    assert voters.status_code == 200, voters.text
    voters_body = voters.json()
    assert voters_body["booth_id"] == str(booth.id)
    assert {"total", "male_count", "female_count", "items"} <= set(voters_body)
    cadres = api_client.get("/api/v1/cadres")
    assert cadres.status_code == 200, cadres.text
    cadres_body = cadres.json()
    assert {"total", "items", "villages", "booths"} <= set(cadres_body)
    for item in cadres_body["items"]:
        assert item["constituency_id"] == str(const.id)
    assert api_client.get("/api/v1/cadres/export.csv").status_code == 200

    # Candidate is denied out-of-scope constituency/booth data
    assert (
        api_client.get(f"/api/v1/geospatial/constituencies/{outside_const.id}/booths").status_code
        == 403
    )
    assert (
        api_client.get(f"/api/v1/geospatial/constituencies/{outside_const.id}/cadres").status_code
        == 403
    )
    assert api_client.get(f"/api/v1/geospatial/booths/{outside_booth.id}/voters").status_code == 403

    # 2. Researcher submits for review; Company Admin approves & publishes
    res_headers = _login(api_client, researcher.email, res_pwd)
    sub_r = api_client.post(f"/api/v1/research-summaries/{summary_id}/submit", headers=res_headers)
    assert sub_r.status_code == 200
    assert sub_r.json()["status"] == "in_review"

    adm_headers = _login(api_client, admin.email, admin_pwd)
    rev_r = api_client.post(
        f"/api/v1/research-summaries/{summary_id}/review",
        headers=adm_headers,
        json={"decision": "approve_publish", "review_notes": "Approved for Candidate view"},
    )
    assert rev_r.status_code == 200
    assert rev_r.json()["status"] == "published"

    # 3. Candidate can now read the published summary (without internal review_notes)
    _login(api_client, candidate.email, cand_pwd)
    pub_list_after = api_client.get("/api/v1/research-summaries/published")
    assert pub_list_after.status_code == 200
    matched = [i for i in pub_list_after.json() if i["id"] == summary_id]
    assert len(matched) == 1
    assert "review_notes" not in matched[0]


def test_next_day_assignment_planner_and_revised_survey_with_photo(
    api_client: TestClient, db_session: Session
) -> None:
    const, booth = _seed_geo(db_session)
    if db_session.scalar(select(ConsentVersion).where(ConsentVersion.is_active.is_(True))) is None:
        db_session.add(
            ConsentVersion(
                version="v1.0-test",
                title="Voluntary Consent",
                notice_text="Participation is voluntary.",
                is_active=True,
            )
        )
        db_session.flush()

    admin, admin_pwd = _mk_user(db_session, role=ROLE_ADMIN, constituency_id=const.id, prefix="adm")
    surveyor, fw_pwd = _mk_user(
        db_session, role=ROLE_FIELD_WORKER, constituency_id=const.id, booth_id=booth.id, prefix="fw"
    )

    adm_headers = _login(api_client, admin.email, admin_pwd)

    # 1. Create and publish the revised optional single-visit field form
    tpl = build_mandrem_v4_revised_template().model_dump()
    sv_res = api_client.post("/api/v1/questionnaires", headers=adm_headers, json=tpl)
    assert sv_res.status_code == 201, sv_res.text
    sv_id = sv_res.json()["id"]
    assert len(sv_res.json()["questions"]) == 15
    assert all(question["is_required"] is False for question in sv_res.json()["questions"])
    question_keys = {question["question_key"] for question in sv_res.json()["questions"]}
    assert {
        "primary_problem",
        "first_problem_to_solve",
        "leader_option_1",
        "leader_option_2",
        "leader_is_among_options",
        "community_self_described",
        "local_government_support",
        "node_influencer_1_name",
        "node_influencer_1_phone",
        "local_institutions",
        "social_influencer_name",
        "social_influencer_phone",
        "node_influencer_2_name",
        "node_influencer_2_phone",
        "surveyor_assessment",
    } == question_keys
    pub_sv = api_client.post(f"/api/v1/questionnaires/{sv_id}/publish", headers=adm_headers)
    assert pub_sv.status_code == 200, pub_sv.text
    assert pub_sv.json()["workflow"]["requires_visit_2"] is False

    # 2. Next-day planner defaults to tomorrow IST
    planner = api_client.get("/api/v1/assignments/daily")
    assert planner.status_code == 200
    assert planner.json()["assignment_date"] == str(tomorrow_ist())

    idem_key = f"planner-{uuid4().hex}"
    create_a = api_client.post(
        "/api/v1/assignments/daily",
        headers={**adm_headers, "Idempotency-Key": idem_key},
        json={
            "booth_id": str(booth.id),
            "field_worker_id": str(surveyor.id),
            "instruction": "Inspect drainage near primary school entrance.",
        },
    )
    assert create_a.status_code == 201, create_a.text
    daily_id = create_a.json()["id"]

    # Idempotency replay returns same assignment; different key triggers 409 duplicate
    replay_a = api_client.post(
        "/api/v1/assignments/daily",
        headers={**adm_headers, "Idempotency-Key": idem_key},
        json={
            "booth_id": str(booth.id),
            "field_worker_id": str(surveyor.id),
            "instruction": "Inspect drainage near primary school entrance.",
        },
    )
    assert replay_a.status_code == 201
    assert replay_a.json()["id"] == daily_id

    dup_a = api_client.post(
        "/api/v1/assignments/daily",
        headers={**adm_headers, "Idempotency-Key": f"other-{uuid4().hex}"},
        json={"booth_id": str(booth.id), "field_worker_id": str(surveyor.id)},
    )
    assert dup_a.status_code == 409

    # PII phone number in instruction is rejected
    pii_a = api_client.post(
        "/api/v1/assignments/daily",
        headers=adm_headers,
        json={
            "assignment_date": "2026-12-28",
            "booth_id": str(booth.id),
            "field_worker_id": str(surveyor.id),
            "instruction": "Call 9876543210 on arrival",
        },
    )
    assert pii_a.status_code == 422

    # 3. Surveyor accepts & starts daily assignment, grants consent, fills 8 questions + photo, submits
    fw_headers = _login(api_client, surveyor.email, fw_pwd)
    # Surveyor cannot create planner assignments
    assert (
        api_client.post(
            "/api/v1/assignments/daily",
            headers=fw_headers,
            json={"booth_id": str(booth.id), "field_worker_id": str(surveyor.id)},
        ).status_code
        == 403
    )

    my_daily = api_client.get("/api/v1/me/daily-assignments")
    assert my_daily.status_code == 200
    assert any(d["id"] == daily_id for d in my_daily.json())

    acc = api_client.post(f"/api/v1/me/daily-assignments/{daily_id}/accept", headers=fw_headers)
    assert acc.status_code == 200
    assert acc.json()["status"] == "accepted"

    started = api_client.post(f"/api/v1/me/daily-assignments/{daily_id}/start", headers=fw_headers)
    assert started.status_code == 200, started.text
    asg_id = started.json()["id"]

    consent_v = api_client.get("/api/v1/consent/active").json()
    c_rec = api_client.post(
        "/api/v1/consent/record",
        headers=fw_headers,
        json={
            "assignment_id": asg_id,
            "consent_version_id": consent_v["id"],
            "outcome": "granted",
        },
    )
    assert c_rec.status_code in (200, 201), c_rec.text

    visit = api_client.post(
        "/api/v1/visits/start",
        headers=fw_headers,
        json={"assignment_id": asg_id, "visit_number": 1},
    ).json()
    visit_id = visit["id"]

    # Optional photo evidence upload (JPEG)
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(11, 31, 73)).save(buf, format="JPEG")
    buf.seek(0)
    up_res = api_client.post(
        f"/api/v1/visits/{visit_id}/evidence",
        headers=fw_headers,
        data={"purpose_acknowledged": "true"},
        files={"file": ("culvert.jpg", buf.getvalue(), "image/jpeg")},
    )
    assert up_res.status_code == 201, up_res.text
    assert up_res.json()["exif_stripped"] is True
    dl_res = api_client.get(up_res.json()["access_url"])
    assert dl_res.status_code == 200

    # Fill all 15 questions with synthetic values that satisfy validation limits.
    q_list = pub_sv.json()["questions"]
    phone_question_keys = {
        "node_influencer_1_phone",
        "social_influencer_phone",
        "node_influencer_2_phone",
    }
    answers = []
    for q in q_list:
        if q["question_type"] == "single_choice":
            answers.append({"question_id": q["id"], "option_ids": [q["options"][0]["id"]]})
        elif q["question_key"] in phone_question_keys:
            answers.append({"question_id": q["id"], "text_value": "9822000001"})
        else:
            answers.append(
                {
                    "question_id": q["id"],
                    "text_value": f"Synthetic field observation for {q['question_key']}",
                }
            )

    sub_res = api_client.post(
        f"/api/v1/visits/{visit_id}/submit",
        headers={**fw_headers, "Idempotency-Key": f"sub-{uuid4().hex}"},
        json={"version_lock": visit["version_lock"], "answers": answers},
    )
    assert sub_res.status_code == 200, sub_res.text
    assert sub_res.json()["assignment_completed"] is True
    assert sub_res.json()["requires_visit_2"] is False

    # Daily assignment automatically transitioned to completed
    _login(api_client, admin.email, admin_pwd)
    planner_after = api_client.get("/api/v1/assignments/daily")
    matched_daily = [a for a in planner_after.json()["assignments"] if a["id"] == daily_id]
    assert matched_daily[0]["status"] == "completed"
