from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import (
    ROLE_ADMIN,
    ROLE_AUDITOR,
    ROLE_COORDINATOR,
    ROLE_FIELD_WORKER,
    ROLE_RESEARCHER,
)
from mapu_api.modules.assignments.models import Assignment, HouseholdReference
from mapu_api.modules.consent.models import ConsentVersion
from mapu_api.modules.intelligence.domain.suppression import (
    SuppressionPolicy,
    apply_partition_suppression,
    check_differencing_risk,
)
from mapu_api.modules.intelligence.services import build_operational_coverage
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    ElectionEvent,
    User,
    UserGeographicScope,
    UserRole,
)
from mapu_api.modules.questionnaires.models import Question, QuestionOption, SurveyVersion
from mapu_api.modules.surveys.models import Response, ResponseSelectedOption, Visit

TEST_PASSWORD = "Synthetic!Password#2026"


def _login(client: TestClient, email: str) -> None:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert response.status_code == 200, response.text


def _user(
    db: Session,
    role: str,
    *,
    scoped_to: tuple[Constituency, Booth | None] | None = None,
) -> User:
    user = User(
        email=f"intelligence-{uuid4()}@example.invalid",
        display_name="Synthetic intelligence user",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_code=role))
    if scoped_to is not None:
        constituency, booth = scoped_to
        db.add(
            UserGeographicScope(
                user_id=user.id,
                constituency_id=constituency.id,
                booth_id=booth.id if booth is not None else None,
            )
        )
    db.flush()
    return user


def _make_ref_and_submitted_visit(
    db: Session,
    *,
    booth: Booth,
    actor: User,
    survey: SurveyVersion,
    consent: ConsentVersion,
    submitted_at: datetime,
    option_id: object,
    yes_no_q_id: object | None = None,
    yes_no_val: bool | None = None,
    choice_q_id: object | None = None,
    text_q_id: object | None = None,
) -> tuple[HouseholdReference, Visit]:
    ref = HouseholdReference(
        booth_id=booth.id,
        reference_code=f"HH-{uuid4().hex[:10].upper()}",
        status="completed",
        is_synthetic=True,
        created_by=actor.id,
    )
    db.add(ref)
    db.flush()
    assignment = Assignment(
        household_reference_id=ref.id,
        booth_id=booth.id,
        field_worker_id=actor.id,
        assigned_by=actor.id,
        status="completed",
        valid_from=submitted_at,
    )
    db.add(assignment)
    db.flush()
    visit = Visit(
        household_reference_id=ref.id,
        assignment_id=assignment.id,
        field_worker_id=actor.id,
        survey_version_id=survey.id,
        consent_version_id=consent.id,
        visit_number=1,
        status="submitted",
        consented_at=submitted_at,
        started_at=submitted_at,
        last_saved_at=submitted_at,
        submitted_at=submitted_at,
    )
    db.add(visit)
    db.flush()
    if choice_q_id is not None:
        resp = Response(visit_id=visit.id, question_id=choice_q_id)  # type: ignore[arg-type]
        resp.selected_options.append(
            ResponseSelectedOption(option_id=option_id)  # type: ignore[arg-type]
        )
        db.add(resp)
    if yes_no_q_id is not None and yes_no_val is not None:
        db.add(
            Response(
                visit_id=visit.id,
                question_id=yes_no_q_id,  # type: ignore[arg-type]
                yes_no_value=yes_no_val,
            )
        )
    if text_q_id is not None:
        db.add(
            Response(
                visit_id=visit.id,
                question_id=text_q_id,  # type: ignore[arg-type]
                text_value="MUST-NOT-LEAK-TEXT",
            )
        )
    db.flush()
    return ref, visit


def test_suppression_primary_complementary_and_differencing_unit() -> None:
    policy = SuppressionPolicy(min_cell_size=10, complementary_suppression=True)

    # Exactly 1 primary suppressed cell triggers complementary suppression on smallest non-zero
    cells = apply_partition_suppression([("roads", 3), ("water", 12), ("power", 25)], policy=policy)
    by_key = {c.key: c for c in cells}
    assert by_key["roads"].suppressed is True
    assert by_key["roads"].count is None
    assert by_key["roads"].reason == "below_minimum_cell_size"
    assert by_key["water"].suppressed is True
    assert by_key["water"].count is None
    assert by_key["water"].reason == "complementary_suppression"
    assert by_key["power"].suppressed is False
    assert by_key["power"].count == 25

    # Two primary suppressed cells need no extra complementary suppression
    cells_two = apply_partition_suppression([("a", 2), ("b", 4), ("c", 20)], policy=policy)
    by_k2 = {c.key: c for c in cells_two}
    assert by_k2["a"].suppressed and by_k2["b"].suppressed
    assert not by_k2["c"].suppressed and by_k2["c"].count == 20

    # Differencing risk catches complement in [1, min_cell_size - 1]
    assert check_differencing_risk(full_scope_total=25, subset_total=20, policy=policy) is True
    assert check_differencing_risk(full_scope_total=25, subset_total=15, policy=policy) is False
    assert check_differencing_risk(full_scope_total=25, subset_total=25, policy=policy) is False


@pytest.mark.integration
def test_operational_aggregates_are_deterministic_and_scope_filtered(
    api_client: TestClient, db_session: Session
) -> None:
    now = datetime.now(UTC)
    constituency = Constituency(
        code=f"INT-{uuid4()}", name="Synthetic intelligence area", status="active"
    )
    other_constituency = Constituency(
        code=f"INT-{uuid4()}", name="Other synthetic area", status="active"
    )
    db_session.add_all([constituency, other_constituency])
    db_session.flush()
    booth = Booth(
        constituency_id=constituency.id,
        code="SYN-01",
        display_name="Synthetic booth one",
        status="active",
    )
    outside_booth = Booth(
        constituency_id=other_constituency.id,
        code="SYN-02",
        display_name="Synthetic booth two",
        status="active",
    )
    db_session.add_all([booth, outside_booth])
    db_session.flush()
    researcher = _user(db_session, ROLE_RESEARCHER, scoped_to=(constituency, booth))

    reference = HouseholdReference(
        booth_id=booth.id,
        reference_code=f"HH-{uuid4().hex[:10]}",
        status="assigned",
        is_synthetic=True,
        created_by=researcher.id,
    )
    unassigned = HouseholdReference(
        booth_id=booth.id,
        reference_code=f"HH-{uuid4().hex[:10]}",
        status="available",
        is_synthetic=True,
        created_by=researcher.id,
    )
    db_session.add_all([reference, unassigned])
    db_session.flush()
    assignment = Assignment(
        household_reference_id=reference.id,
        booth_id=booth.id,
        field_worker_id=researcher.id,
        assigned_by=researcher.id,
        status="completed",
        valid_from=now,
    )
    survey = SurveyVersion(
        code=f"INT-{uuid4()}",
        version_number=1,
        title="Synthetic published survey",
        status="published",
        created_by=researcher.id,
    )
    consent = ConsentVersion(
        version=uuid4().hex,
        locale="en",
        title="Synthetic consent",
        notice_text="Synthetic test only.",
        content_hash="0" * 64,
    )
    db_session.add_all([assignment, survey, consent])
    db_session.flush()
    visit = Visit(
        household_reference_id=reference.id,
        assignment_id=assignment.id,
        field_worker_id=researcher.id,
        survey_version_id=survey.id,
        consent_version_id=consent.id,
        visit_number=1,
        status="submitted",
        consented_at=now,
        started_at=now,
        last_saved_at=now,
        submitted_at=now,
    )
    db_session.add(visit)
    db_session.flush()

    _login(api_client, researcher.email)
    url = "/api/v1/intelligence/coverage"
    first = api_client.get(url, params={"constituency_id": str(constituency.id)})
    second = api_client.get(url, params={"constituency_id": str(constituency.id)})
    assert first.status_code == second.status_code == 200
    body = first.json()
    assert body["suppression"]["min_cell_size"] == 10
    assert body["suppression"]["policy_status"] == "provisional_pending_privacy_owner"
    # Small counts (1 and 2) MUST be suppressed at API boundary
    booth_metrics = {m["metric_id"]: m for m in body["items"][0]["metrics"]}
    assert booth_metrics["references_assigned_share"]["suppressed"] is True
    assert booth_metrics["references_assigned_share"]["numerator"] is None
    # No household reference codes leaked
    assert reference.reference_code not in first.text
    assert unassigned.reference_code not in first.text

    # Metric definitions endpoint
    defs = api_client.get("/api/v1/intelligence/metrics/definitions")
    assert defs.status_code == 200
    assert any(d["metric_id"] == "visit_1_progress" for d in defs.json())

    # Internal low-level helper keeps exact deterministic calculation
    items = build_operational_coverage(
        db_session,
        booth_ids={booth.id},
        constituency_id=constituency.id,
        start=None,
        end=None,
        limit=25,
        offset=0,
    )
    assert len(items) == 1
    assert items[0].booth_id == booth.id
    metrics = {metric.metric_id: metric for metric in items[0].metrics}
    assert (
        metrics["references_assigned_share"].numerator,
        metrics["references_assigned_share"].denominator,
    ) == (1, 2)
    assert (
        metrics["unassigned_references"].numerator,
        metrics["unassigned_references"].denominator,
    ) == (1, 2)
    assert (
        metrics["visit_1_progress"].numerator,
        metrics["visit_1_progress"].denominator,
    ) == (1, 1)
    assert metrics["completed_submissions"].numerator == 1
    assert [m.model_dump(exclude={"calculated_at"}) for m in items[0].metrics] == [
        m.model_dump(exclude={"calculated_at"})
        for m in build_operational_coverage(
            db_session,
            booth_ids={booth.id},
            constituency_id=constituency.id,
            start=None,
            end=None,
            limit=25,
            offset=0,
        )[0].metrics
    ]

    # Out-of-scope booth denied
    denied = api_client.get(url, params={"booth_id": str(outside_booth.id)})
    assert denied.status_code == 403

    # Historical context explicitly unavailable even with ElectionEvent metadata and 0 rows
    db_session.add(
        ElectionEvent(
            constituency_id=constituency.id,
            election_year=2022,
            election_type="ASSEMBLY",
            title="2022 Synthetic Event Metadata Only",
            source_reference="https://ceo.goa.gov.in/form-20/",
        )
    )
    db_session.flush()
    historical = api_client.get(
        "/api/v1/intelligence/historical-context",
        params={"constituency_id": str(constituency.id)},
    )
    assert historical.status_code == 200
    assert historical.json()["status"] == "unavailable"
    assert historical.json()["source_reference"] is None


@pytest.mark.integration
def test_community_issues_suppression_differencing_insights_and_empty_scope(
    api_client: TestClient, db_session: Session
) -> None:
    now = datetime.now(UTC)
    prev_dt = now - timedelta(days=30)

    constituency = Constituency(code=f"ISS-{uuid4().hex[:6]}", name="Issue Area", status="active")
    empty_c = Constituency(code=f"EMP-{uuid4().hex[:6]}", name="Empty Area", status="active")
    db_session.add_all([constituency, empty_c])
    db_session.flush()
    b1 = Booth(constituency_id=constituency.id, code="B01", display_name="Booth 1", status="active")
    b2 = Booth(constituency_id=constituency.id, code="B02", display_name="Booth 2", status="active")
    b_empty = Booth(constituency_id=empty_c.id, code="E01", display_name="Empty", status="active")
    db_session.add_all([b1, b2, b_empty])
    db_session.flush()

    admin = _user(db_session, ROLE_ADMIN, scoped_to=(constituency, None))
    empty_researcher = _user(db_session, ROLE_RESEARCHER, scoped_to=(empty_c, b_empty))

    survey = SurveyVersion(
        code=f"ISS-SV-{uuid4().hex[:6]}",
        version_number=1,
        title="Community Issue Instrument",
        status="published",
        created_by=admin.id,
    )
    consent = ConsentVersion(
        version=uuid4().hex,
        locale="en",
        title="Synthetic consent",
        notice_text="Synthetic only.",
        content_hash="1" * 64,
    )
    db_session.add_all([survey, consent])
    db_session.flush()

    q_choice = Question(
        survey_version_id=survey.id,
        question_key="top_issue",
        prompt_text="Primary local issue?",
        question_type="single_choice",
        visit_stage="visit_1",
        display_order=1,
        is_required=True,
    )
    q_yn = Question(
        survey_version_id=survey.id,
        question_key="street_light_ok",
        prompt_text="Are streetlights working?",
        question_type="yes_no",
        visit_stage="visit_1",
        display_order=2,
        is_required=True,
    )
    q_text = Question(
        survey_version_id=survey.id,
        question_key="short_note",
        prompt_text="Short note?",
        question_type="short_structured",
        visit_stage="visit_1",
        display_order=3,
        is_required=False,
    )
    db_session.add_all([q_choice, q_yn, q_text])
    db_session.flush()

    opt_roads = QuestionOption(
        question_id=q_choice.id, option_code="roads", option_label="Roads", display_order=1
    )
    opt_water = QuestionOption(
        question_id=q_choice.id, option_code="water", option_label="Water", display_order=2
    )
    opt_power = QuestionOption(
        question_id=q_choice.id, option_code="power", option_label="Power", display_order=3
    )
    db_session.add_all([opt_roads, opt_water, opt_power])
    db_session.flush()

    # Booth 1 (current period): 14 roads, 11 water, 3 power => power is <10 (primary suppressed),
    # water (11) is smallest other non-zero (complementary suppressed!), roads (14) visible.
    for _ in range(14):
        _make_ref_and_submitted_visit(
            db_session,
            booth=b1,
            actor=admin,
            survey=survey,
            consent=consent,
            submitted_at=now,
            choice_q_id=q_choice.id,
            option_id=opt_roads.id,
            yes_no_q_id=q_yn.id,
            yes_no_val=True,
            text_q_id=q_text.id,
        )
    for _ in range(11):
        _make_ref_and_submitted_visit(
            db_session,
            booth=b1,
            actor=admin,
            survey=survey,
            consent=consent,
            submitted_at=now,
            choice_q_id=q_choice.id,
            option_id=opt_water.id,
            yes_no_q_id=q_yn.id,
            yes_no_val=False,
        )
    for _ in range(3):
        _make_ref_and_submitted_visit(
            db_session,
            booth=b1,
            actor=admin,
            survey=survey,
            consent=consent,
            submitted_at=now,
            choice_q_id=q_choice.id,
            option_id=opt_power.id,
            yes_no_q_id=q_yn.id,
            yes_no_val=True,
        )

    # Booth 2: only 4 responses => filtering b1 alone leaves complement=4 (<10) => differencing_risk!
    for _ in range(4):
        _make_ref_and_submitted_visit(
            db_session,
            booth=b2,
            actor=admin,
            survey=survey,
            consent=consent,
            submitted_at=prev_dt,
            choice_q_id=q_choice.id,
            option_id=opt_roads.id,
        )

    _login(api_client, admin.email)

    # Capture SQL statements to verify aggregate GROUP BY (no SELECT * raw text)
    statements: list[str] = []
    bind = db_session.get_bind()

    def _capture(_conn, _cursor, statement, _params, _ctx, _many):
        statements.append(statement.lower())

    event.listen(bind, "before_cursor_execute", _capture)
    try:
        res_all = api_client.get(
            "/api/v1/intelligence/community-issues",
            params={
                "constituency_id": str(constituency.id),
                "survey_version_id": str(survey.id),
                "period_start": now.date().isoformat(),
                "period_end": now.date().isoformat(),
            },
        )
    finally:
        event.remove(bind, "before_cursor_execute", _capture)

    assert res_all.status_code == 200
    assert "MUST-NOT-LEAK-TEXT" not in res_all.text
    assert any("group by" in s for s in statements)
    # short_structured text question excluded
    q_keys = {q["question_key"] for q in res_all.json()["items"]}
    assert q_keys == {"top_issue", "street_light_ok"}

    # Differencing risk: filtering only booth b1 when full scope has 4 extra rows in b2 (<10)
    res_b1 = api_client.get(
        "/api/v1/intelligence/community-issues",
        params={"booth_id": str(b1.id), "survey_version_id": str(survey.id)},
    )
    assert res_b1.status_code == 200
    choice_b1 = next(q for q in res_b1.json()["items"] if q["question_key"] == "top_issue")
    assert choice_b1["total_suppressed"] is True
    assert choice_b1["suppression_reason"] == "differencing_risk"

    # Full scope primary + complementary suppression + deterministic insight check
    res_full = api_client.get(
        "/api/v1/intelligence/community-issues",
        params={"constituency_id": str(constituency.id), "survey_version_id": str(survey.id)},
    )
    assert res_full.status_code == 200
    choice_full = next(q for q in res_full.json()["items"] if q["question_key"] == "top_issue")
    cats = {c["category_code"]: c for c in choice_full["categories"]}
    assert cats["power"]["suppressed"] is True
    assert cats["power"]["suppression_reason"] == "below_minimum_cell_size"
    assert cats["water"]["suppressed"] is True
    assert cats["water"]["suppression_reason"] == "complementary_suppression"
    assert cats["roads"]["suppressed"] is False
    assert cats["roads"]["count"] == 18

    ins_1 = api_client.get(
        "/api/v1/intelligence/insights",
        params={"constituency_id": str(constituency.id), "survey_version_id": str(survey.id)},
    )
    ins_2 = api_client.get(
        "/api/v1/intelligence/insights",
        params={"constituency_id": str(constituency.id), "survey_version_id": str(survey.id)},
    )
    assert ins_1.status_code == ins_2.status_code == 200
    items_1 = ins_1.json()["items"]
    items_2 = ins_2.json()["items"]
    assert len(items_1) >= 1
    assert [{k: v for k, v in i.items() if k != "calculated_at"} for i in items_1] == [
        {k: v for k, v in i.items() if k != "calculated_at"} for i in items_2
    ]
    issue_insight = next(i for i in items_1 if i["category"] == "community_issues")
    assert f"survey_version:{survey.id}" in issue_insight["evidence_refs"]
    assert issue_insight["numerator"] == 18
    assert issue_insight["denominator"] == 32

    # Empty dataset returns empty/zero metrics cleanly with no fabricated insights
    _login(api_client, empty_researcher.email)
    emp_ov = api_client.get(
        "/api/v1/intelligence/overview", params={"constituency_id": str(empty_c.id)}
    )
    assert emp_ov.status_code == 200
    emp_sum = {m["metric_id"]: m for m in emp_ov.json()["summary_metrics"]}
    assert emp_sum["references_assigned_share"]["denominator"] == 0
    assert emp_sum["references_assigned_share"]["ratio"] is None

    emp_ins = api_client.get(
        "/api/v1/intelligence/insights",
        params={"constituency_id": str(empty_c.id), "survey_version_id": str(survey.id)},
    )
    assert emp_ins.status_code == 200
    emp_items = emp_ins.json()["items"]
    assert [i for i in emp_items if i["category"] == "community_issues"] == []
    assert [i for i in emp_items if i["category"] == "survey_progress"] == []
    assert [i for i in emp_items if i["category"] == "workload_balance"] == []
    assert len(emp_items) == 1
    assert emp_items[0]["category"] == "operational_coverage"
    assert (emp_items[0]["numerator"], emp_items[0]["denominator"]) == (0, 1)


@pytest.mark.integration
def test_intelligence_denies_unauthorised_roles_and_unscoped_accounts(
    api_client: TestClient, db_session: Session
) -> None:
    constituency = Constituency(code=f"INT-{uuid4()}", name="Synthetic", status="active")
    db_session.add(constituency)
    db_session.flush()
    booth = Booth(
        constituency_id=constituency.id,
        code="SYN-01",
        display_name="Synthetic booth",
        status="active",
    )
    db_session.add(booth)
    db_session.flush()

    for role in (ROLE_FIELD_WORKER, ROLE_COORDINATOR, ROLE_AUDITOR):
        u = _user(db_session, role, scoped_to=(constituency, booth))
        _login(api_client, u.email)
        assert api_client.get("/api/v1/intelligence/overview").status_code == 403
        assert api_client.get("/api/v1/intelligence/community-issues").status_code == 403
        assert api_client.get("/api/v1/intelligence/insights").status_code == 403

    researcher = _user(db_session, ROLE_RESEARCHER)
    _login(api_client, researcher.email)
    response = api_client.get("/api/v1/intelligence/overview")
    assert response.status_code == 403
