"""Tests for Automated Family-Wise Survey Export and Household Response Propagation."""

from __future__ import annotations

from datetime import UTC, datetime
from io import BytesIO
from uuid import uuid4

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from mapu_api.modules.questionnaires.models import Question, SurveyVersion
from mapu_api.modules.surveys.family_schemas import (
    BoothPreferenceSummaryRowOut,
    FamilyAnswerIn,
    FamilyFeedbackIn,
    FamilyMemberIn,
    FamilyMembersSaveRequest,
    FamilySurveyReportOut,
    FamilySurveyReportRowOut,
    SharedBoothIssuesIn,
)
from mapu_api.modules.surveys.family_service import (
    build_family_surveys_excel,
    query_family_survey_report,
    save_family_members_and_survey,
    start_family_interview,
)
from mapu_api.modules.surveys.models import ElectorRelationshipVerification

EXPECTED_DAILY_HEADERS = [
    "Serial Number",
    "Booth Number",
    "House Number",
    "Voter Name",
    "Colour",
    "First Priority",
    "Issue Reported",
]


def _ensure_first_priority_question(db_session: Session, sv_id) -> Question:
    q = (
        db_session.query(Question)
        .filter(
            Question.survey_version_id == sv_id,
            Question.question_key == "first_priority_issue",
        )
        .first()
    )
    if q is None:
        q = Question(
            survey_version_id=sv_id,
            question_key="first_priority_issue",
            prompt_text="2. Booth people choices — 1st choice",
            question_type="short_structured",
            visit_stage="visit_1",
            display_order=1,
            is_required=False,
        )
        db_session.add(q)
        db_session.flush()
    return q


def _confirm_link(db_session: Session, a_id, b_id, rel: str, surveyor_id):
    db_session.add(
        ElectorRelationshipVerification(
            person_a_elector_id=a_id,
            person_b_elector_id=b_id,
            proposed_relationship=rel,
            confirmed_relationship=rel,
            verification_status="confirmed",
            evidence_category="STRONG_SOURCE_MATCH",
            evidence_source="electoral_roll",
            verified_by_user_id=surveyor_id,
            verified_at=datetime.now(UTC),
        )
    )
    db_session.flush()


def test_household_propagation_father_mother_son_and_isolation(
    db_session: Session, seed_family_fixture
):
    booth_37, booth_38, _booth_99, surveyor, electors_37, e38, _e99 = seed_family_fixture(
        elector_count=10
    )
    sv = db_session.query(SurveyVersion).filter(SurveyVersion.status == "published").first()
    fp_q = _ensure_first_priority_question(db_session, sv.id)

    # Family 1 (House 12A in Booth 37): Father [0], Mother [1], Son [2]
    father, mother, son = electors_37[0], electors_37[1], electors_37[2]
    for m in (father, mother, son):
        m.house_no = "12A"
    father.full_name = "XY Parsekar"
    mother.full_name = "PY Parsekar"
    son.full_name = "DY Parsekar"

    # Unrelated family with SAME surname in DIFFERENT house 13B (Booth 37)
    other_house = electors_37[3]
    other_house.house_no = "13B"
    other_house.full_name = "AB Parsekar"

    # Unconsented person at 12A (must NOT receive propagated answers)
    declined_person = electors_37[4]
    declined_person.house_no = "12A"
    declined_person.full_name = "Declined Member"

    # Different booth (Booth 38) with identical house number 12A (must NOT merge across booths)
    e38.house_no = "12A"
    e38.full_name = "Cross Booth Same House"
    db_session.flush()

    _confirm_link(db_session, father.id, mother.id, "wife", surveyor.id)
    _confirm_link(db_session, father.id, son.id, "son", surveyor.id)
    _confirm_link(db_session, father.id, e38.id, "brother", surveyor.id)  # diff booth

    auth_booths = {booth_37.id, booth_38.id}

    # Interview ONLY Father (Family 1)
    s1 = start_family_interview(
        db_session,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        primary_elector_id=father.id,
        consent_granted=True,
    )
    save_family_members_and_survey(
        db_session,
        visit_id=s1.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        payload=FamilyMembersSaveRequest(
            version_lock=s1.version_lock,
            members=[
                FamilyMemberIn(
                    elector_id=father.id,
                    is_primary=True,
                    consent_granted=True,
                    colour_grade="green",
                    personal_issue="Road damage",
                ),
                FamilyMemberIn(
                    elector_id=declined_person.id,
                    is_primary=False,
                    consent_granted=False,  # Explicitly unconsented
                    personal_issue="Must not appear",
                ),
            ],
            answers=[
                FamilyAnswerIn(
                    question_id=fp_q.id,
                    elector_id=None,
                    text_value="Water supply",
                )
            ],
            shared_booth_issues=SharedBoothIssuesIn(categories=["Drainage"]),
            family_feedback=FamilyFeedbackIn(comments="Prompt fix"),
            submit=True,
        ),
    )

    # Interview Other House 13B separately with different response
    s2 = start_family_interview(
        db_session,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        primary_elector_id=other_house.id,
        consent_granted=True,
    )
    save_family_members_and_survey(
        db_session,
        visit_id=s2.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        payload=FamilyMembersSaveRequest(
            version_lock=s2.version_lock,
            members=[
                FamilyMemberIn(
                    elector_id=other_house.id,
                    is_primary=True,
                    consent_granted=True,
                    colour_grade="red",
                    personal_issue="Street lighting",
                )
            ],
            answers=[
                FamilyAnswerIn(
                    question_id=fp_q.id,
                    elector_id=None,
                    text_value="Drainage",
                )
            ],
            submit=True,
        ),
    )

    report = query_family_survey_report(
        db_session, authorized_booth_ids=auth_booths, status="submitted"
    )
    # Expect 4 exported rows: Father, Mother, Son (12A) + Other House (13B)
    # Excluded: declined_person (unconsented), e38 (different booth)
    assert report.total_rows == 4
    assert report.data_quality.total_submitted_interviews == 2
    assert report.data_quality.total_household_propagated_rows == 2
    assert report.data_quality.consent_excluded_records >= 1

    by_id = {r.serial_number: r for r in report.rows}
    assert father.serial_number in by_id
    assert mother.serial_number in by_id
    assert son.serial_number in by_id
    assert other_house.serial_number in by_id
    assert declined_person.serial_number not in by_id
    assert e38.serial_number not in by_id

    for ser in (father.serial_number, mother.serial_number, son.serial_number):
        assert by_id[ser].colour_grade == "green"
        assert by_id[ser].first_priority == "Water supply"
        assert by_id[ser].issue_reported == "Road damage; Drainage"
    assert by_id[father.serial_number].is_propagated is False
    assert by_id[mother.serial_number].is_propagated is True
    assert by_id[son.serial_number].is_propagated is True

    # Other house 13B keeps its own response
    assert by_id[other_house.serial_number].colour_grade == "red"
    assert by_id[other_house.serial_number].first_priority == "Drainage"
    assert by_id[other_house.serial_number].issue_reported == "Street lighting"

    xlsx = build_family_surveys_excel(report)
    wb = load_workbook(BytesIO(xlsx))
    assert wb.sheetnames[:3] == [
        "Daily Family Survey",
        "Household Mapping Audit",
        "Data Quality",
    ]

    ws = wb["Daily Family Survey"]
    assert ws.freeze_panes == "A2"
    assert [ws.cell(row=1, column=i).value for i in range(1, 8)] == EXPECTED_DAILY_HEADERS
    assert ws.max_row == 5  # 1 header + 4 rows
    # Sorted by Booth -> House Number (12A before 13B) -> Serial Number
    assert ws.cell(row=2, column=3).value == "12A"
    assert ws.cell(row=3, column=3).value == "12A"
    assert ws.cell(row=4, column=3).value == "12A"
    assert ws.cell(row=5, column=3).value == "13B"


def test_missing_answers_display_not_recorded_and_preference_summary_sheet():
    from datetime import date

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
                survey_date_ist=date(2026, 12, 30),
                submission_status="submitted",
                primary_voter_name="Neeta Parsekar",
                voter_name="Neeta Parsekar",
                house_no=None,
                relative_name="Suresh Parsekar",
                relative_type="Husband",
                serial_number=11,
                colour_grade="not_recorded",
                first_priority=None,
                issue_reported=None,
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
    ws = wb["Daily Family Survey"]
    assert ws.cell(row=2, column=3).value == "Not Recorded"
    assert ws.cell(row=2, column=5).value == "Not Recorded"
    assert ws.cell(row=2, column=6).value == "Not Recorded"
    assert ws.cell(row=2, column=7).value == "Not Recorded"
    assert "Booth Preference Summary" in wb.sheetnames


def test_consent_excluded_counts_scope_and_fully_consented_zero(
    db_session: Session, seed_family_fixture
):
    import pytest

    from mapu_api.core.errors import AppError

    booth_37, booth_38, booth_99, surveyor, electors_37, _e38, e99 = seed_family_fixture(
        elector_count=6
    )

    # 1. Fully consented family in booth_38 -> 0 consent_excluded_records
    s38 = start_family_interview(
        db_session,
        field_worker_id=surveyor.id,
        authorized_booths={booth_38.id},
        primary_elector_id=_e38.id,
        consent_granted=True,
    )
    save_family_members_and_survey(
        db_session,
        visit_id=s38.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths={booth_38.id},
        payload=FamilyMembersSaveRequest(
            version_lock=s38.version_lock,
            members=[
                FamilyMemberIn(
                    elector_id=_e38.id,
                    is_primary=True,
                    consent_granted=True,
                    colour_grade="green",
                )
            ],
            submit=True,
        ),
    )
    r38 = query_family_survey_report(
        db_session, authorized_booth_ids={booth_38.id}, status="submitted"
    )
    assert r38.data_quality.consent_excluded_records == 0

    # 2. Declined primary interview in booth_37 (no consenting visit created)
    with pytest.raises(AppError) as exc:
        start_family_interview(
            db_session,
            field_worker_id=surveyor.id,
            authorized_booths={booth_37.id},
            primary_elector_id=electors_37[0].id,
            consent_granted=False,
        )
    assert exc.value.code == "CONSENT_DECLINED"

    # 3. Declined primary interview in unauthorized booth_99 must NOT be counted for booth_37
    with pytest.raises(AppError):
        start_family_interview(
            db_session,
            field_worker_id=surveyor.id,
            authorized_booths={booth_99.id},
            primary_elector_id=e99.id,
            consent_granted=False,
        )

    # 4. Consented visit in booth_37 with 2 declined family members
    s37 = start_family_interview(
        db_session,
        field_worker_id=surveyor.id,
        authorized_booths={booth_37.id},
        primary_elector_id=electors_37[1].id,
        consent_granted=True,
    )
    save_family_members_and_survey(
        db_session,
        visit_id=s37.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths={booth_37.id},
        payload=FamilyMembersSaveRequest(
            version_lock=s37.version_lock,
            members=[
                FamilyMemberIn(
                    elector_id=electors_37[1].id,
                    is_primary=True,
                    consent_granted=True,
                    colour_grade="yellow",
                ),
                FamilyMemberIn(
                    elector_id=electors_37[2].id,
                    is_primary=False,
                    consent_granted=False,
                    personal_issue="Private issue 1",
                ),
                FamilyMemberIn(
                    elector_id=electors_37[3].id,
                    is_primary=False,
                    consent_granted=False,
                    personal_issue="Private issue 2",
                ),
            ],
            submit=True,
        ),
    )

    from zoneinfo import ZoneInfo

    r37 = query_family_survey_report(
        db_session,
        authorized_booth_ids={booth_37.id},
        survey_date=datetime.now(ZoneInfo("Asia/Kolkata")).date(),
        status="submitted",
    )
    assert r37.total_rows == 1  # Only consented primary exported
    assert r37.data_quality.consent_excluded_records == 3  # 1 declined start + 2 declined members
    xlsx = build_family_surveys_excel(r37)
    assert b"Private issue 1" not in xlsx
    assert b"Private issue 2" not in xlsx


def test_shared_booth_issues_and_follow_up_priority_fallback_in_excel(
    db_session: Session, seed_family_fixture
):
    booth_37, booth_38, _booth_99, surveyor, electors_37, _e38, _e99 = seed_family_fixture(
        elector_count=4
    )
    primary = electors_37[0]
    primary.house_no = "45B"
    db_session.flush()

    started = start_family_interview(
        db_session,
        field_worker_id=surveyor.id,
        authorized_booths={booth_37.id, booth_38.id},
        primary_elector_id=primary.id,
        consent_granted=True,
    )
    save_family_members_and_survey(
        db_session,
        visit_id=started.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths={booth_37.id, booth_38.id},
        payload=FamilyMembersSaveRequest(
            version_lock=started.version_lock,
            members=[
                FamilyMemberIn(
                    elector_id=primary.id,
                    is_primary=True,
                    consent_granted=True,
                    colour_grade="yellow",
                    follow_up_priority="Urgent",
                )
            ],
            shared_booth_issues=SharedBoothIssuesIn(
                categories=["Water Supply"],
                notes="Low pressure in morning",
            ),
            submit=True,
        ),
    )

    report = query_family_survey_report(
        db_session,
        authorized_booth_ids={booth_37.id},
        booth_id=booth_37.id,
        status="submitted",
    )
    assert report.total_rows == 1
    row = report.rows[0]
    assert row.first_priority == "Urgent"
    assert row.issue_reported == "Water Supply | Low pressure in morning"

    xlsx = build_family_surveys_excel(report)
    wb = load_workbook(BytesIO(xlsx))
    ws = wb["Daily Family Survey"]
    assert [ws.cell(row=1, column=i).value for i in range(1, 8)] == EXPECTED_DAILY_HEADERS
    assert ws.cell(row=2, column=1).value == primary.serial_number
    assert ws.cell(row=2, column=2).value == booth_37.code
    assert ws.cell(row=2, column=3).value == "45B"
    assert ws.cell(row=2, column=5).value == "Yellow"
    assert ws.cell(row=2, column=6).value == "Urgent"
    assert ws.cell(row=2, column=7).value == "Water Supply | Low pressure in morning"


def test_automatic_house_number_propagation_without_manual_links(
    db_session: Session, seed_family_fixture
):
    booth_37, _booth_38, _booth_99, surveyor, electors_37, _e38, _e99 = seed_family_fixture(
        elector_count=6
    )
    sv = db_session.query(SurveyVersion).filter(SurveyVersion.status == "published").first()
    fp_q = _ensure_first_priority_question(db_session, sv.id)

    # 4 family members sharing house_no "88A" in booth_37, with NO manual ElectorRelationshipVerification
    dad, mom, son, daughter = electors_37[0], electors_37[1], electors_37[2], electors_37[3]
    for m in (dad, mom, son, daughter):
        m.house_no = "88A"
    electors_37[4].house_no = "89B"
    electors_37[5].house_no = "90C"
    db_session.flush()

    started = start_family_interview(
        db_session,
        field_worker_id=surveyor.id,
        authorized_booths={booth_37.id},
        primary_elector_id=dad.id,
        consent_granted=True,
    )
    save_family_members_and_survey(
        db_session,
        visit_id=started.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths={booth_37.id},
        payload=FamilyMembersSaveRequest(
            version_lock=started.version_lock,
            members=[
                FamilyMemberIn(
                    elector_id=dad.id,
                    is_primary=True,
                    consent_granted=True,
                    colour_grade="green",
                    personal_issue="Power cuts",
                )
            ],
            answers=[
                FamilyAnswerIn(
                    question_id=fp_q.id,
                    elector_id=None,
                    text_value="Electricity",
                )
            ],
            submit=True,
        ),
    )

    report = query_family_survey_report(
        db_session,
        authorized_booth_ids={booth_37.id},
        booth_id=booth_37.id,
        status="submitted",
    )
    assert report.total_families == 1
    assert report.total_rows == 4
    assert report.data_quality.total_household_propagated_rows == 3
    assert [r.house_no for r in report.rows] == ["88A", "88A", "88A", "88A"]
    assert all(r.colour_grade == "green" for r in report.rows)
    assert all(r.first_priority == "Electricity" for r in report.rows)
    assert all(r.issue_reported == "Power cuts" for r in report.rows)
