from datetime import UTC, datetime, timedelta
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
    ROLE_AUDITOR,
    ROLE_COORDINATOR,
    ROLE_FIELD_WORKER,
    ROLE_RESEARCHER,
)
from mapu_api.modules.assignments.models import Assignment, BoothElector, HouseholdReference
from mapu_api.modules.consent.models import ConsentDisposition, ConsentVersion
from mapu_api.modules.intelligence.schemas import (
    BoothCoverage,
    CommunityIssuesResponse,
    HistoricalContextResponse,
    InsightsResponse,
    IssueCategoryCount,
    MetricValue,
    OperationalCoverageResponse,
    QuestionIssueDistribution,
    SuppressionMetadata,
)
from mapu_api.modules.organisation.models import (
    AuditEvent,
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)
from mapu_api.modules.questionnaires.models import Question, QuestionOption, SurveyVersion
from mapu_api.modules.reports.daily_export import (
    _consent_eligibility,
    _voter_record_status,
    build_daily_survey_workbook,
)
from mapu_api.modules.reports.schemas import DriveIntegrationStatusOut
from mapu_api.modules.reports.service import WORKSHEET_NAMES, AssembledReport
from mapu_api.modules.reports.xlsx_generator import (
    build_safe_filename,
    generate_report_xlsx,
    sanitize_excel_cell,
)
from mapu_api.modules.surveys.models import Response, ResponseSelectedOption, Visit

TEST_PASSWORD = "Synthetic!Password#2026"
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def test_formula_injection_sanitization_and_safe_filename() -> None:
    assert sanitize_excel_cell("=SUM(A1:A10)") == "'=SUM(A1:A10)"
    assert sanitize_excel_cell("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0"
    assert sanitize_excel_cell("-2+3") == "'-2+3"
    assert sanitize_excel_cell("@SUM(1+1)") == "'@SUM(1+1)"
    assert sanitize_excel_cell('  =HYPERLINK("x")') == '\'  =HYPERLINK("x")'
    assert sanitize_excel_cell("Mandrem Booth 01") == "Mandrem Booth 01"
    assert sanitize_excel_cell(42) == 42
    assert (
        build_safe_filename("AC 01 / Mandrem!", "20261220")
        == "mapu-report-ac-01-mandrem-20261220.xlsx"
    )


def test_xlsx_generator_worksheets_suppression_zero_denom_and_formula_safety() -> None:
    now = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)
    sup = SuppressionMetadata(
        min_cell_size=10,
        policy_version="provisional-min10-v1",
        policy_status="provisional_pending_privacy_owner",
        complementary_suppression=True,
        suppressed_cell_count=2,
    )
    b_id = uuid4()
    sv_id = uuid4()
    q_id = uuid4()
    report = AssembledReport(
        constituency_code="SYN-01",
        constituency_name="=EVIL_CONSTITUENCY()",
        scope_label="SYN-01 — Synthetic",
        period_start=None,
        period_end=None,
        generated_at=now,
        booth_names_by_code={"B01": '+HYPERLINK("http://bad")'},
        operational=OperationalCoverageResponse(
            constituency_id=None,
            period_start=None,
            period_end=None,
            summary_metrics=[
                MetricValue(
                    metric_id="booth_active_coverage",
                    numerator=1,
                    denominator=1,
                    ratio=1.0,
                    definition="Active booths / total booths",
                    period_start=None,
                    period_end=None,
                    calculated_at=now,
                ),
                MetricValue(
                    metric_id="visit_2_progress",
                    numerator=0,
                    denominator=0,
                    ratio=None,
                    definition="Submitted V2 / eligible V2",
                    period_start=None,
                    period_end=None,
                    calculated_at=now,
                ),
                MetricValue(
                    metric_id="pending_assignments",
                    numerator=None,
                    denominator=20,
                    ratio=None,
                    definition="Pending / assigned",
                    period_start=None,
                    period_end=None,
                    calculated_at=now,
                    suppressed=True,
                    suppression_reason="below_minimum_cell_size",
                ),
            ],
            items=[
                BoothCoverage(
                    booth_id=b_id,
                    booth_code="B01",
                    metrics=[
                        MetricValue(
                            metric_id="references_assigned_share",
                            numerator=None,
                            denominator=None,
                            ratio=None,
                            definition="Assigned / total",
                            period_start=None,
                            period_end=None,
                            calculated_at=now,
                            suppressed=True,
                            suppression_reason="below_minimum_cell_size",
                        )
                    ],
                )
            ],
            total_booths=1,
            limit=100,
            offset=0,
            suppression=sup,
        ),
        community_issues=CommunityIssuesResponse(
            constituency_id=None,
            booth_id=None,
            survey_version_id=sv_id,
            period_start=None,
            period_end=None,
            calculated_at=now,
            items=[
                QuestionIssueDistribution(
                    survey_version_id=sv_id,
                    survey_code="SYN-Q",
                    survey_version_number=1,
                    survey_title="Synthetic",
                    question_id=q_id,
                    question_key="top_issue",
                    prompt_text="@FormulaPrompt",
                    question_type="single_choice",
                    visit_stage="visit_1",
                    total_responses=28,
                    total_suppressed=False,
                    categories=[
                        IssueCategoryCount(
                            category_code="roads",
                            category_label="Roads",
                            count=14,
                            share=0.5,
                            suppressed=False,
                        ),
                        IssueCategoryCount(
                            category_code="water",
                            category_label="Water",
                            count=None,
                            share=None,
                            suppressed=True,
                            suppression_reason="complementary_suppression",
                        ),
                        IssueCategoryCount(
                            category_code="power",
                            category_label="Power",
                            count=None,
                            share=None,
                            suppressed=True,
                            suppression_reason="below_minimum_cell_size",
                        ),
                    ],
                )
            ],
            suppression=sup,
        ),
        insights=InsightsResponse(
            constituency_id=None,
            booth_id=None,
            period_start=None,
            period_end=None,
            calculated_at=now,
            items=[],
            suppression=sup,
        ),
        historical_context=HistoricalContextResponse(constituency_id=None, booth_id=None),
        drive_status=DriveIntegrationStatusOut(),
    )

    xlsx_bytes = generate_report_xlsx(report)
    wb = load_workbook(BytesIO(xlsx_bytes))
    assert wb.sheetnames == WORKSHEET_NAMES

    # Formula injection neutralized on Booth Coverage & Community Issues
    ws_booth = wb["Booth Coverage"]
    assert ws_booth["B5"].value == '\'+HYPERLINK("http://bad")'
    assert "Suppressed" in str(ws_booth["C5"].value)

    ws_issues = wb["Community Issues"]
    assert ws_issues["C5"].value == "'@FormulaPrompt"
    assert ws_issues["E5"].value == 14
    assert ws_issues["E6"].value == "Suppressed"
    assert "complementary" in str(ws_issues["H6"].value)
    assert "N=10" in str(ws_issues["H7"].value)

    # Zero denominator handled cleanly on Survey Completion
    ws_comp = wb["Survey Completion"]
    assert ws_comp["D5"].value == "N/A (0 denominator)"

    # Historical Context explicitly Unavailable
    ws_hist = wb["Historical Context"]
    assert ws_hist["B4"].value == "Unavailable"
    assert ws_hist["B6"].value == "Unavailable"


def _login(client: TestClient, email: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert res.status_code == 200, res.text
    csrf = client.cookies.get("mapu_csrf")
    assert csrf
    return csrf


def _seed_user(
    db: Session, role: str, *, scoped_to: tuple[Constituency, Booth | None] | None = None
) -> User:
    user = User(
        email=f"rep-{uuid4()}@example.invalid",
        display_name=f"Synthetic {role}",
        password_hash=hash_password(TEST_PASSWORD),
        status="active",
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_code=role))
    if scoped_to is not None:
        c, b = scoped_to
        db.add(
            UserGeographicScope(user_id=user.id, constituency_id=c.id, booth_id=b.id if b else None)
        )
    db.flush()
    return user


@pytest.mark.integration
def test_report_export_end_to_end_security_suppression_audit_and_determinism(
    api_client: TestClient, db_session: Session
) -> None:
    now = datetime.now(UTC)
    c1 = Constituency(code=f"REP-C1-{uuid4().hex[:5]}", name="Synthetic Area 1", status="active")
    c2 = Constituency(code=f"REP-C2-{uuid4().hex[:5]}", name="Other Area", status="active")
    db_session.add_all([c1, c2])
    db_session.flush()
    b1 = Booth(
        constituency_id=c1.id, code="B01", display_name="Govt School Booth 1", status="active"
    )
    b2 = Booth(constituency_id=c2.id, code="B99", display_name="Other Booth", status="active")
    db_session.add_all([b1, b2])
    db_session.flush()

    researcher = _seed_user(db_session, ROLE_RESEARCHER, scoped_to=(c1, b1))
    survey = SurveyVersion(
        code=f"REP-SV-{uuid4().hex[:5]}",
        version_number=1,
        title="Synthetic Pilot Survey",
        status="published",
        created_by=researcher.id,
    )
    consent = ConsentVersion(
        version=uuid4().hex,
        locale="en",
        title="Synthetic consent",
        notice_text="Synthetic only.",
        content_hash="2" * 64,
    )
    db_session.add_all([survey, consent])
    db_session.flush()

    q = Question(
        survey_version_id=survey.id,
        question_key="priority_issue",
        prompt_text="Top community issue?",
        question_type="single_choice",
        visit_stage="visit_1",
        display_order=1,
        is_required=True,
    )
    db_session.add(q)
    db_session.flush()
    opt_a = QuestionOption(
        question_id=q.id, option_code="roads", option_label="Roads", display_order=1
    )
    opt_b = QuestionOption(
        question_id=q.id, option_code="water", option_label="Water", display_order=2
    )
    opt_c = QuestionOption(
        question_id=q.id, option_code="power", option_label="Power", display_order=3
    )
    db_session.add_all([opt_a, opt_b, opt_c])
    db_session.flush()

    secret_ref_codes: list[str] = []
    for opt, count in ((opt_a, 13), (opt_b, 11), (opt_c, 2)):
        for _ in range(count):
            code = f"HH-{uuid4().hex[:10].upper()}"
            secret_ref_codes.append(code)
            ref = HouseholdReference(
                booth_id=b1.id,
                reference_code=code,
                status="completed",
                is_synthetic=True,
                created_by=researcher.id,
            )
            db_session.add(ref)
            db_session.flush()
            a = Assignment(
                household_reference_id=ref.id,
                booth_id=b1.id,
                field_worker_id=researcher.id,
                assigned_by=researcher.id,
                status="completed",
                valid_from=now,
            )
            db_session.add(a)
            db_session.flush()
            v = Visit(
                household_reference_id=ref.id,
                assignment_id=a.id,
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
            db_session.add(v)
            db_session.flush()
            resp = Response(visit_id=v.id, question_id=q.id)
            resp.selected_options.append(ResponseSelectedOption(option_id=opt.id))
            db_session.add(resp)
    db_session.commit()

    csrf = _login(api_client, researcher.email)

    daily_export = api_client.get(
        "/api/v1/reports/daily-survey-export",
        params={
            "period_start": now.date().isoformat(),
            "period_end": now.date().isoformat(),
            "survey_version_id": str(survey.id),
        },
    )
    assert daily_export.status_code == 200
    assert daily_export.headers["content-type"].startswith(XLSX_MIME)
    assert daily_export.headers["content-disposition"].startswith("attachment;")
    assert daily_export.headers["cache-control"] == "no-store"
    assert daily_export.headers["x-content-type-options"] == "nosniff"
    daily_workbook = load_workbook(BytesIO(daily_export.content))
    assert "Elector Validation" in daily_workbook.sheetnames
    daily_response_text = " ".join(
        str(cell.value)
        for sheet_name in ("Master Survey Responses", "Response Detail", "Visit Metadata")
        for row in daily_workbook[sheet_name].iter_rows()
        for cell in row
        if cell.value is not None
    )
    assert "Elector ID" not in daily_response_text
    assert "Assignment ID" not in daily_response_text
    outside_scope = api_client.get(
        "/api/v1/reports/daily-survey-export",
        params={"booth_id": str(b2.id)},
    )
    assert outside_scope.status_code == 403
    invalid_daily_period = api_client.get(
        "/api/v1/reports/daily-survey-export",
        params={
            "period_start": (now.date() + timedelta(days=1)).isoformat(),
            "period_end": now.date().isoformat(),
        },
    )
    assert invalid_daily_period.status_code == 422

    admin = _seed_user(db_session, ROLE_ADMIN)
    db_session.commit()
    _login(api_client, admin.email)
    admin_daily_export = api_client.get(
        "/api/v1/reports/daily-survey-export",
        params={
            "period_start": now.date().isoformat(),
            "period_end": now.date().isoformat(),
            "survey_version_id": str(survey.id),
        },
    )
    assert admin_daily_export.status_code == 200
    assert admin_daily_export.headers["content-type"].startswith(XLSX_MIME)

    # Drive status explicitly pending_configuration
    ds = api_client.get("/api/v1/reports/drive-status")
    assert ds.status_code == 200
    assert ds.json()["configured"] is False
    assert ds.json()["status"] == "pending_configuration"

    # Re-authenticate the researcher because the previous requests used the admin session.
    csrf = _login(api_client, researcher.email)

    # Invalid reporting period rejected
    bad_period = api_client.post(
        "/api/v1/reports/export.xlsx",
        headers={"X-CSRF-Token": csrf},
        json={
            "constituency_id": str(c1.id),
            "period_start": "2026-12-20",
            "period_end": "2026-12-01",
        },
    )
    assert bad_period.status_code == 422

    # Out-of-scope booth rejected
    oob = api_client.post(
        "/api/v1/reports/export.xlsx",
        headers={"X-CSRF-Token": csrf},
        json={"booth_id": str(b2.id)},
    )
    assert oob.status_code == 403

    # Export twice and confirm deterministic cell values
    exp1 = api_client.post(
        "/api/v1/reports/export.xlsx",
        headers={"X-CSRF-Token": csrf},
        json={"constituency_id": str(c1.id), "survey_version_id": str(survey.id)},
    )
    exp2 = api_client.post(
        "/api/v1/reports/export.xlsx",
        headers={"X-CSRF-Token": csrf},
        json={"constituency_id": str(c1.id), "survey_version_id": str(survey.id)},
    )
    assert exp1.status_code == exp2.status_code == 200
    assert exp1.headers["content-type"].startswith(XLSX_MIME)
    assert 'attachment; filename="mapu-report-' in exp1.headers["content-disposition"]
    assert exp1.headers["x-content-type-options"] == "nosniff"

    wb1 = load_workbook(BytesIO(exp1.content))
    wb2 = load_workbook(BytesIO(exp2.content))
    assert wb1.sheetnames == WORKSHEET_NAMES
    # Verify Community Issues suppression (power <10 primary, water complementary, roads=13)
    ws_i1 = wb1["Community Issues"]
    ws_i2 = wb2["Community Issues"]
    assert ws_i1["E5"].value == ws_i2["E5"].value == 13
    assert ws_i1["E6"].value == "Suppressed"
    assert ws_i1["E7"].value == "Suppressed"

    # Ensure zero household reference codes appear in any worksheet cell
    all_text = " ".join(
        str(cell.value)
        for sheet in wb1.worksheets
        for row in sheet.iter_rows()
        for cell in row
        if cell.value is not None
    )
    for ref_code in secret_ref_codes[:5]:
        assert ref_code not in all_text

    # Audit events recorded
    events = list(
        db_session.scalars(
            select(AuditEvent).where(
                AuditEvent.actor_user_id == researcher.id,
                AuditEvent.action == "report.xlsx_exported",
            )
        )
    )
    assert len(events) == 2

    # Unauthorised roles denied
    for role in (ROLE_FIELD_WORKER, ROLE_COORDINATOR, ROLE_AUDITOR):
        u = _seed_user(db_session, role, scoped_to=(c1, b1))
        db_session.commit()
        u_csrf = _login(api_client, u.email)
        assert (
            api_client.post(
                "/api/v1/reports/export.xlsx",
                headers={"X-CSRF-Token": u_csrf},
                json={"constituency_id": str(c1.id)},
            ).status_code
            == 403
        )
        assert api_client.get("/api/v1/reports/daily-survey-export").status_code == 403


@pytest.mark.integration
def test_master_export_has_ten_synthetic_voter_rows_and_downloadable_workbook(
    db_session: Session,
) -> None:
    """Generate a local synthetic workbook artifact; the fixture rolls back all seed rows."""
    from pathlib import Path

    from mapu_api.modules.organisation.models import utc_now

    now = utc_now()
    suffix = uuid4().hex[:6]
    constituency = Constituency(code=f"SYN-{suffix}", name="Synthetic Export Area", status="active")
    db_session.add(constituency)
    db_session.flush()
    booth = Booth(
        constituency_id=constituency.id,
        code=f"SYN-{suffix}",
        display_name="Synthetic Booth",
        status="active",
    )
    db_session.add(booth)
    db_session.flush()
    worker = _seed_user(db_session, ROLE_RESEARCHER)
    survey = SurveyVersion(
        code=f"SYN-{suffix}",
        version_number=1,
        title="Synthetic Export Survey",
        status="published",
        created_by=worker.id,
    )
    consent_version = ConsentVersion(
        version=f"SYN-{suffix}",
        locale="en",
        title="Synthetic Consent",
        notice_text="Synthetic test only.",
        content_hash="a" * 64,
    )
    db_session.add_all([survey, consent_version])
    db_session.flush()
    question = Question(
        survey_version_id=survey.id,
        question_key="service_priority",
        prompt_text="Which service needs attention?",
        question_type="single_choice",
        visit_stage="visit_1",
        display_order=1,
        is_required=True,
    )
    db_session.add(question)
    db_session.flush()
    option = QuestionOption(
        question_id=question.id, option_code="roads", option_label="Roads", display_order=1
    )
    db_session.add(option)
    db_session.flush()

    for serial in range(1, 11):
        elector = BoothElector(
            booth_id=booth.id,
            serial_number=serial,
            full_name=f"Synthetic Voter {suffix}-{serial:02d}",
            address="Synthetic address",
            is_synthetic=True,
        )
        household = HouseholdReference(
            booth_id=booth.id,
            reference_code=f"SYN-{suffix}-{serial:02d}",
            status="completed",
            is_synthetic=True,
            created_by=worker.id,
        )
        db_session.add_all([elector, household])
        db_session.flush()
        assignment = Assignment(
            household_reference_id=household.id,
            booth_id=booth.id,
            elector_id=elector.id,
            field_worker_id=worker.id,
            assigned_by=worker.id,
            status="completed",
            valid_from=now,
        )
        db_session.add(assignment)
        db_session.flush()
        db_session.add(
            ConsentDisposition(
                assignment_id=assignment.id,
                household_reference_id=household.id,
                consent_version_id=consent_version.id,
                field_worker_id=worker.id,
                outcome="granted",
                recorded_at=now,
            )
        )
        visit = Visit(
            household_reference_id=household.id,
            assignment_id=assignment.id,
            field_worker_id=worker.id,
            survey_version_id=survey.id,
            consent_version_id=consent_version.id,
            visit_number=1,
            status="submitted",
            consented_at=now,
            started_at=now,
            last_saved_at=now,
            submitted_at=now,
        )
        db_session.add(visit)
        db_session.flush()
        response = Response(visit_id=visit.id, question_id=question.id)
        response.selected_options.append(ResponseSelectedOption(option_id=option.id))
        db_session.add(response)
    db_session.flush()

    xlsx_bytes, counts = build_daily_survey_workbook(
        db_session,
        booth_id=booth.id,
        survey_version_id=survey.id,
        authorized_booth_ids={booth.id},
        environment_name="synthetic-test",
    )
    workbook = load_workbook(BytesIO(xlsx_bytes))
    assert workbook.sheetnames == [
        "Master Survey Responses",
        "Elector Validation",
        "Visit Metadata",
        "Response Detail",
        "Data Quality",
        "Data Quality Summary",
        "Executive Summary",
        "Survey Summary",
        "Voter Lookup Exceptions",
        "Diary Backfill Template",
        "Data Dictionary",
    ]
    master = workbook["Master Survey Responses"]
    assert master["A1"].value == "Anonymous Visit Reference"
    assert master["B1"].value == "Consent Eligibility"
    assert master["C1"].value == "Booth Number"
    assert master["D1"].value == "Which service needs attention?"
    assert master["B2"].value == "ELIGIBLE — Explicitly granted"
    assert master["D2"].value == "Roads"
    assert master.max_row == 11
    assert all(master.cell(row, 1).value for row in range(2, 12))
    validation = workbook["Elector Validation"]
    assert validation["A1"].value == "Voter Name"
    assert validation["B1"].value == "Voter Record Status"
    assert {validation.cell(row, 1).value for row in range(2, 12)} == {
        f"Synthetic Voter {suffix}-{serial:02d}" for serial in range(1, 11)
    }
    assert counts["total_visits"] == counts["submitted_visits"] == 10
    assert counts["matched_voter_links"] == 10
    assert len(validation.conditional_formatting["B2:B11"]) == 4
    quality_summary = workbook["Data Quality Summary"]
    assert quality_summary["A2"].value == "Matched"
    assert quality_summary["B2"].value == 10
    assert workbook["Response Detail"]["E2"].value == "Roads"
    response_sheet_text = " ".join(
        str(cell.value)
        for sheet_name in ("Master Survey Responses", "Response Detail", "Visit Metadata")
        for row in workbook[sheet_name].iter_rows()
        for cell in row
        if cell.value is not None
    )
    assert "Synthetic Voter" not in response_sheet_text
    assert "Elector ID" not in " ".join(str(cell.value) for cell in master[1])

    artifact_dir = Path(__file__).resolve().parents[3] / "artifacts"
    artifact_dir.mkdir(exist_ok=True)
    (artifact_dir / "mapU_Master_Survey_Responses_SYNTHETIC.xlsx").write_bytes(xlsx_bytes)


@pytest.mark.integration
def test_voter_record_status_for_booths_37_38_and_40(db_session: Session) -> None:
    now = datetime.now(UTC)
    suffix = uuid4().hex[:6]
    worker = _seed_user(db_session, ROLE_RESEARCHER)
    constituency = Constituency(code=f"VAL-{suffix}", name="Validation Area", status="active")
    db_session.add(constituency)
    db_session.flush()
    booths = {
        number: Booth(
            constituency_id=constituency.id,
            code=str(number),
            display_name=f"Synthetic Booth {number}",
            status="active",
        )
        for number in (37, 38, 40)
    }
    db_session.add_all(booths.values())
    db_session.flush()
    survey = SurveyVersion(
        code=f"VAL-{suffix}",
        version_number=1,
        title="Validation Survey",
        status="published",
        created_by=worker.id,
    )
    consent_version = ConsentVersion(
        version=f"VAL-{suffix}",
        locale="en",
        title="Validation Consent",
        notice_text="Synthetic test only.",
        content_hash="b" * 64,
    )
    db_session.add_all([survey, consent_version])
    db_session.flush()
    question = Question(
        survey_version_id=survey.id,
        question_key="civic_issue",
        prompt_text="What civic issue was raised?",
        question_type="short_structured",
        visit_stage="visit_1",
        display_order=1,
        is_required=False,
    )
    db_session.add(question)
    db_session.flush()

    voter37 = BoothElector(
        booth_id=booths[37].id,
        serial_number=1,
        full_name="Synthetic Booth 37 Voter",
        address="Synthetic address",
        is_synthetic=True,
    )
    voter40 = BoothElector(
        booth_id=booths[40].id,
        serial_number=1,
        full_name="Synthetic Booth 40 Voter",
        address="Synthetic address",
        is_synthetic=True,
    )
    db_session.add_all([voter37, voter40])
    db_session.flush()

    cases = [
        (37, "matched", voter37, "completed", "granted"),
        (38, "ambiguous", voter37, "completed", "granted"),
        (38, "unmatched", None, "completed", None),
        (40, "ineligible", voter40, "completed", "declined"),
    ]
    for booth_number, case_name, elector, _household_status, consent_outcome in cases:
        household = HouseholdReference(
            booth_id=booths[booth_number].id,
            reference_code=f"VAL-{suffix}-{booth_number}-{case_name}",
            status="completed",
            is_synthetic=True,
            created_by=worker.id,
        )
        db_session.add(household)
        db_session.flush()
        assignment = Assignment(
            household_reference_id=household.id,
            booth_id=booths[booth_number].id,
            elector_id=elector.id if elector else None,
            field_worker_id=worker.id,
            assigned_by=worker.id,
            status="declined" if consent_outcome == "declined" else "completed",
            valid_from=now,
        )
        db_session.add(assignment)
        db_session.flush()
        if consent_outcome is not None:
            db_session.add(
                ConsentDisposition(
                    assignment_id=assignment.id,
                    household_reference_id=household.id,
                    consent_version_id=consent_version.id,
                    field_worker_id=worker.id,
                    outcome=consent_outcome,
                    recorded_at=now,
                )
            )
        visit = Visit(
            household_reference_id=household.id,
            assignment_id=assignment.id,
            field_worker_id=worker.id,
            survey_version_id=survey.id,
            consent_version_id=consent_version.id,
            visit_number=1,
            status="submitted",
            consented_at=now,
            started_at=now,
            last_saved_at=now,
            submitted_at=now,
        )
        db_session.add(visit)
        db_session.flush()
        db_session.add(
            Response(visit_id=visit.id, question_id=question.id, text_value="Synthetic civic issue")
        )
    db_session.flush()

    expected = {
        37: {"GREEN — Exact voter ID, booth, and serial verified"},
        38: {"YELLOW — Booth or serial mismatch", "YELLOW — Missing voter linkage"},
        40: {"RED — Consent explicitly declined"},
    }
    for booth_number, expected_statuses in expected.items():
        content, _counts = build_daily_survey_workbook(
            db_session,
            booth_id=booths[booth_number].id,
            authorized_booth_ids={booths[booth_number].id},
            environment_name="synthetic-test",
        )
        workbook = load_workbook(BytesIO(content))
        master = workbook["Master Survey Responses"]
        assert master["C1"].value == "Booth Number"
        validation = workbook["Elector Validation"]
        assert {
            validation.cell(row, 2).value for row in range(2, validation.max_row + 1)
        } == expected_statuses
        summary = workbook["Data Quality Summary"]
        counts_by_status = {
            summary.cell(row, 1).value: summary.cell(row, 2).value
            for row in range(2, summary.max_row + 1)
        }
        expected_counts = {
            37: {"Matched": 1, "Unmatched": 0, "Ambiguous": 0},
            38: {"Matched": 0, "Unmatched": 1, "Ambiguous": 1},
            40: {"Matched": 0, "Unmatched": 0, "Ambiguous": 0},
        }[booth_number]
        assert {key: counts_by_status[key] for key in expected_counts} == expected_counts
        assert counts_by_status["Consent-ineligible"] == (1 if booth_number == 40 else 0)
        assert counts_by_status["Consent not verified"] == (1 if booth_number == 38 else 0)
        detail = workbook["Response Detail"]
        if booth_number == 37:
            assert detail["E2"].value == "Synthetic civic issue"
            assert master["B2"].value == "ELIGIBLE — Explicitly granted"
        else:
            withheld_rows = [
                row
                for row in range(2, detail.max_row + 1)
                if detail.cell(row, 9).value.startswith("WITHHELD")
            ]
            assert withheld_rows
            assert all(detail.cell(row, 5).value in (None, "") for row in withheld_rows)
            if booth_number == 38:
                assert any(
                    detail.cell(row, 9).value == "INCLUDED — Granted consent"
                    and detail.cell(row, 5).value == "Synthetic civic issue"
                    for row in range(2, detail.max_row + 1)
                )
        if booth_number == 40:
            assert master["B2"].value == "INELIGIBLE — Explicitly declined"


def test_voter_record_status_marks_unavailable_source_grey() -> None:
    booth_id = uuid4()
    assignment = Assignment(
        booth_id=booth_id,
        elector_id=uuid4(),
        status="completed",
    )
    status, category = _voter_record_status(assignment, None, None, None)
    assert status == "GREY — Source record unavailable"
    assert category == "source_unavailable"


def test_voter_record_status_marks_booth_and_duplicate_serial_ambiguity() -> None:
    elector_id, elector_booth_id = uuid4(), uuid4()
    elector = BoothElector(
        id=elector_id,
        booth_id=elector_booth_id,
        serial_number=7,
        full_name="Synthetic Voter",
        address="Synthetic address",
    )
    assignment = Assignment(
        booth_id=uuid4(),
        elector_id=elector_id,
        status="completed",
    )
    status, category = _voter_record_status(assignment, elector, None, None)
    assert status == "YELLOW — Booth or serial mismatch"
    assert category == "ambiguous"

    assignment.booth_id = elector_booth_id
    status, category = _voter_record_status(assignment, elector, None, None, duplicate_serial=True)
    assert status == "YELLOW — Booth or serial mismatch"
    assert category == "ambiguous"

    assignment.booth_id = elector_booth_id
    household = HouseholdReference(booth_id=uuid4(), status="completed")
    status, category = _voter_record_status(assignment, elector, household, None)
    assert status == "YELLOW — Booth or serial mismatch"
    assert category == "ambiguous"

    household.booth_id = elector_booth_id
    elector.serial_number = 0
    status, category = _voter_record_status(assignment, elector, household, None)
    assert status == "YELLOW — Booth or serial mismatch"
    assert category == "ambiguous"


def test_consent_eligibility_requires_explicit_grant() -> None:
    assignment = Assignment(booth_id=uuid4(), status="completed")
    household = HouseholdReference(booth_id=assignment.booth_id, status="completed")
    assert _consent_eligibility(assignment, household, None) == (
        "NOT VERIFIED — Consent record missing",
        False,
    )

    granted = ConsentDisposition(outcome="granted")
    assert _consent_eligibility(assignment, household, granted) == (
        "ELIGIBLE — Explicitly granted",
        True,
    )
    declined = ConsentDisposition(outcome="declined")
    assert _consent_eligibility(assignment, household, declined) == (
        "INELIGIBLE — Explicitly declined",
        False,
    )

    household.status = "inactive"
    assert _consent_eligibility(assignment, household, granted) == (
        "INELIGIBLE — Assignment or household state",
        False,
    )
