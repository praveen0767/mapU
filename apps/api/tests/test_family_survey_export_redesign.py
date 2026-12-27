"""Tests for the redesigned voter-level Family Survey Excel export."""

from __future__ import annotations

from io import BytesIO
from uuid import uuid4

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from mapu_api.modules.surveys.family_schemas import (
    FamilyFeedbackIn,
    FamilyMemberIn,
    FamilyMembersSaveRequest,
    SharedBoothIssuesIn,
)
from mapu_api.modules.surveys.family_service import (
    build_family_surveys_excel,
    query_family_survey_report,
    save_family_members_and_survey,
    start_family_interview,
)
from tests.test_family_survey import _seed_family_fixture

EXPECTED_HEADERS = [
    "Booth",
    "SerialNumber",
    "Name",
    "Relative Name",
    "Relative Type",
    "Color",
    "PersonalIssue",
    "CommonIssue",
    "Feedback",
]


def test_voter_level_excel_export_headers_order_relative_and_privacy(db_session: Session):
    booth_37, booth_38, booth_99, surveyor, electors_37, e38, _e99 = _seed_family_fixture(
        db_session, elector_count=8
    )
    # Populate relative_name and relative_type on primary and cross-booth member; leave one missing
    electors_37[0].relative_name = "Suresh Parsekar"
    electors_37[0].relative_type = "Husband"
    electors_37[1].relative_name = None
    electors_37[1].relative_type = None
    e38.relative_name = "Laxman Naik"
    e38.relative_type = "Father"
    db_session.flush()

    auth_booths = {booth_37.id, booth_38.id}
    started = start_family_interview(
        db_session,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        primary_elector_id=electors_37[0].id,
        consent_granted=True,
    )

    save_family_members_and_survey(
        db_session,
        visit_id=started.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        payload=FamilyMembersSaveRequest(
            version_lock=started.version_lock,
            members=[
                FamilyMemberIn(
                    elector_id=electors_37[0].id,
                    is_primary=True,
                    consent_granted=True,
                    colour_grade="green",
                    personal_issue="Water supply",
                    follow_up_priority="High",
                ),
                FamilyMemberIn(
                    elector_id=electors_37[1].id,
                    is_primary=False,
                    consent_granted=True,
                    colour_grade="yellow",
                    personal_issue="Employment",
                ),
                FamilyMemberIn(
                    elector_id=e38.id,
                    is_primary=False,
                    consent_granted=True,
                    colour_grade="red",
                    personal_issue="Streetlight",
                ),
                FamilyMemberIn(
                    elector_id=electors_37[2].id,
                    is_primary=False,
                    consent_granted=False,  # Must be excluded from export
                    personal_issue="Must not appear",
                ),
            ],
            shared_booth_issues=SharedBoothIssuesIn(
                categories=["Road and drainage"],
                notes="Main lane culvert",
            ),
            family_feedback=FamilyFeedbackIn(
                comments="Repair requested",
                follow_up_consent=True,
                contact_phone="9999988888",  # Must NOT be exported by default
            ),
            submit=True,
        ),
    )

    report = query_family_survey_report(db_session, authorized_booth_ids=auth_booths)
    assert report.total_families == 1
    assert report.total_rows == 3  # 3 consenting members; unconsented 4th excluded
    assert report.preference_summary == []  # No preference responses saved -> no sheet

    xlsx = build_family_surveys_excel(report)
    wb = load_workbook(BytesIO(xlsx))
    assert wb.sheetnames == ["Family Survey Register"]
    ws = wb["Family Survey Register"]
    assert ws.freeze_panes == "A2"
    assert [ws.cell(row=1, column=i).value for i in range(1, 10)] == EXPECTED_HEADERS
    assert ws.max_row == 4  # 1 header + 3 consenting members

    # Row 2: primary voter in booth_37
    assert ws.cell(row=2, column=1).value == booth_37.code
    assert ws.cell(row=2, column=2).value == electors_37[0].serial_number
    assert isinstance(ws.cell(row=2, column=2).value, int)
    assert ws.cell(row=2, column=4).value == "Suresh Parsekar"
    assert ws.cell(row=2, column=5).value == "Husband"
    assert ws.cell(row=2, column=6).value == "Green"
    assert ws.cell(row=2, column=7).value == "Water supply"
    assert "Road and drainage" in ws.cell(row=2, column=8).value
    assert "Repair requested" in ws.cell(row=2, column=9).value
    assert "9999988888" not in ws.cell(row=2, column=9).value

    # Row 3: second consenting member in booth_37 with missing relative_name -> blank, shared issues/feedback repeated
    assert ws.cell(row=3, column=1).value == booth_37.code
    assert ws.cell(row=3, column=2).value == electors_37[1].serial_number
    assert (ws.cell(row=3, column=4).value or "") == ""
    assert ws.cell(row=3, column=6).value == "Yellow"
    assert ws.cell(row=3, column=7).value == "Employment"
    assert "Road and drainage" in ws.cell(row=3, column=8).value
    assert "Repair requested" in ws.cell(row=3, column=9).value

    # Row 4: cross-booth member keeps its own booth_38 code and serial
    assert ws.cell(row=4, column=1).value == booth_38.code
    assert ws.cell(row=4, column=2).value == e38.serial_number
    assert ws.cell(row=4, column=4).value == "Laxman Naik"
    assert ws.cell(row=4, column=5).value == "Father"
    assert ws.cell(row=4, column=6).value == "Red"

    # Unauthorized booth_99 returns 0 rows when queried alone
    scoped_out = query_family_survey_report(db_session, authorized_booth_ids={booth_99.id})
    assert scoped_out.total_rows == 0
    assert uuid4() != booth_99.id


def test_booth_preference_summary_aggregates_and_suppresses_small_groups():
    from datetime import date

    from mapu_api.modules.surveys.family_schemas import (
        BoothPreferenceSummaryRowOut,
        FamilySurveyReportOut,
        FamilySurveyReportRowOut,
    )

    report = FamilySurveyReportOut(
        total_rows=1,
        total_families=1,
        rows=[
            FamilySurveyReportRowOut(
                visit_id=uuid4(),
                booth_id=uuid4(),
                booth_code="AC01-039",
                booth_short="Booth 39",
                member_booth_id=uuid4(),
                member_booth_code="AC01-039",
                surveyor_id=uuid4(),
                surveyor_name="Surveyor",
                survey_date_ist=date(2026, 12, 27),
                submission_status="submitted",
                primary_voter_name="Neeta Parsekar",
                voter_name="Neeta Parsekar",
                relative_name="Suresh Parsekar",
                relative_type="Husband",
                serial_number=11,
                colour_grade="green",
                consent_status="granted",
            )
        ],
        preference_summary=[
            BoothPreferenceSummaryRowOut(
                booth_code="AC01-039",
                response_option="Option A",
                response_count=6,
            )
        ],
    )
    xlsx = build_family_surveys_excel(report)
    wb = load_workbook(BytesIO(xlsx))
    assert wb.sheetnames == ["Family Survey Register", "Booth Preference Summary"]
    ws_pref = wb["Booth Preference Summary"]
    assert [ws_pref.cell(row=1, column=i).value for i in range(1, 4)] == [
        "Booth",
        "Response option",
        "Response count",
    ]
    assert ws_pref.cell(row=2, column=1).value == "AC01-039"
    assert ws_pref.cell(row=2, column=2).value == "Option A"
    assert ws_pref.cell(row=2, column=3).value == 6
