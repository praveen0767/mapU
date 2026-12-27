from __future__ import annotations

from datetime import UTC, datetime
from io import BytesIO
from uuid import uuid4

import pytest
from openpyxl import load_workbook
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.assignments.models import Assignment, BoothElector, HouseholdReference
from mapu_api.modules.consent.models import ConsentDisposition, ConsentVersion
from mapu_api.modules.organisation.models import Booth, Constituency, User
from mapu_api.modules.questionnaires.models import Question, QuestionOption, SurveyVersion
from mapu_api.modules.surveys.family_schemas import (
    FamilyAnswerIn,
    FamilyFeedbackIn,
    FamilyInterviewStartRequest,
    FamilyMemberIn,
    FamilyMembersSaveRequest,
    SharedBoothIssuesIn,
)
from mapu_api.modules.surveys.family_service import (
    build_family_surveys_excel,
    get_elector_for_family,
    get_family_survey_detail,
    list_my_family_surveys,
    query_family_survey_report,
    save_family_members_and_survey,
    search_electors_for_family,
    start_family_interview,
)
from mapu_api.modules.surveys.models import Response, Visit, VisitElector


def _seed_family_fixture(db: Session, elector_count: int = 12):
    now = datetime.now(UTC)
    const = Constituency(
        code=f"AC-{uuid4().hex[:6]}",
        name="Mandrem Test",
        status="active",
    )
    db.add(const)
    db.flush()

    booth_37 = Booth(
        constituency_id=const.id,
        code=f"AC01-037-{uuid4().hex[:4]}",
        display_name="Government Primary School, Chonsai (North)",
        status="active",
    )
    booth_38 = Booth(
        constituency_id=const.id,
        code=f"AC01-038-{uuid4().hex[:4]}",
        display_name="Government Primary School, Chonsai (South)",
        status="active",
    )
    booth_99 = Booth(
        constituency_id=const.id,
        code=f"AC01-099-{uuid4().hex[:4]}",
        display_name="Unauthorised Booth 99",
        status="active",
    )
    db.add_all([booth_37, booth_38, booth_99])
    db.flush()

    surveyor = User(
        username=f"surveyor-{uuid4().hex[:6]}",
        display_name="Aditya Test",
        status="active",
    )
    db.add(surveyor)
    db.flush()

    consent = db.query(ConsentVersion).filter(ConsentVersion.is_active.is_(True)).first()
    if consent is None:
        consent = ConsentVersion(
            version=f"v-{uuid4().hex[:6]}",
            locale="en",
            title="Test Consent",
            notice_text="Consent text",
            content_hash=uuid4().hex,
            is_active=True,
            approved_at=now,
        )
        db.add(consent)

    sv = db.query(SurveyVersion).filter(SurveyVersion.status == "published").first()
    if sv is None:
        sv = SurveyVersion(
            code=f"FAM-TEST-{uuid4().hex[:4]}",
            version_number=1,
            title="Family Test",
            status="published",
            created_by=surveyor.id,
            published_by=surveyor.id,
            published_at=now,
        )
        db.add(sv)

    electors_37 = []
    for i in range(1, elector_count + 1):
        e = BoothElector(
            booth_id=booth_37.id,
            serial_number=i,
            full_name=f"VOTER MEMBER {i:02d}",
            relative_name="FATHER NAME",
            house_no=f"H-{i}",
            address="Chonsai Parcem",
            availability_status="available",
            is_synthetic=True,
        )
        electors_37.append(e)

    e38 = BoothElector(
        booth_id=booth_38.id,
        serial_number=101,
        full_name="CROSS BOOTH MEMBER",
        address="Chonsai South",
        availability_status="available",
        is_synthetic=True,
    )
    e99 = BoothElector(
        booth_id=booth_99.id,
        serial_number=201,
        full_name="UNAUTHORISED BOOTH VOTER",
        address="Other Booth",
        availability_status="available",
        is_synthetic=True,
    )
    db.add_all([*electors_37, e38, e99])
    db.flush()
    return booth_37, booth_38, booth_99, surveyor, electors_37, e38, e99


def test_search_and_auto_booth_detection(db_session: Session):
    booth_37, booth_38, _b99, _surveyor, electors_37, _e38, _e99 = _seed_family_fixture(db_session)
    res_name = search_electors_for_family(
        db_session,
        authorized_booths={booth_37.id, booth_38.id},
        q="voter member 03",
    )
    assert len(res_name) == 1
    assert res_name[0].elector_id == electors_37[2].id
    assert res_name[0].booth_id == booth_37.id

    res_serial = search_electors_for_family(
        db_session,
        authorized_booths={booth_37.id, booth_38.id},
        q="101",
    )
    assert any(item.booth_id == booth_38.id for item in res_serial)

    # Backend elector preselection lookup validates booth authorization
    resolved = get_elector_for_family(
        db_session,
        authorized_booths={booth_37.id, booth_38.id},
        elector_id=electors_37[0].id,
    )
    assert resolved.booth_id == booth_37.id
    with pytest.raises(AppError) as exc_unauth:
        get_elector_for_family(
            db_session,
            authorized_booths={booth_37.id},
            elector_id=_e99.id,
        )
    assert exc_unauth.value.status_code == 403


def test_family_survey_1_5_10_members_independent_grades_and_export(db_session: Session):
    booth_37, booth_38, _booth_99, surveyor, electors_37, e38, _e99 = _seed_family_fixture(
        db_session, elector_count=12
    )
    auth_booths = {booth_37.id, booth_38.id}

    # Start family interview from primary voter (auto-detects booth_37)
    started = start_family_interview(
        db_session,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        primary_elector_id=electors_37[0].id,
        consent_granted=True,
    )
    assert started.booth_id == booth_37.id
    assert len(started.members) == 1
    assert started.members[0].is_primary is True

    # Consent defaults to False on schema
    assert (
        FamilyInterviewStartRequest(primary_elector_id=electors_37[0].id).consent_granted is False
    )
    assert FamilyMemberIn(elector_id=electors_37[0].id).consent_granted is False

    # Save draft with 5 consenting members + 1 non-consenting member (must be excluded!)
    members_5 = [
        FamilyMemberIn(
            elector_id=electors_37[0].id,
            is_primary=True,
            consent_granted=True,
            family_connection="Self",
            colour_grade="green",
            personal_issue="Job needed",
            personal_issue_category="Employment / Livelihood",
        ),
        FamilyMemberIn(
            elector_id=electors_37[1].id,
            is_primary=False,
            consent_granted=True,
            family_connection="Spouse",
            colour_grade="yellow",
            personal_issue="Ration card update",
        ),
        FamilyMemberIn(
            elector_id=electors_37[2].id,
            is_primary=False,
            consent_granted=True,
            family_connection="Parent",
            colour_grade="red",
            personal_issue="Pension delay",
        ),
        FamilyMemberIn(
            elector_id=electors_37[3].id,
            is_primary=False,
            consent_granted=True,
            family_connection="Child",
            colour_grade="not_recorded",
        ),
        FamilyMemberIn(
            elector_id=e38.id,  # Cross-booth authorized member
            is_primary=False,
            consent_granted=True,
            family_connection="Brother / Sister",
            colour_grade="green",
        ),
        FamilyMemberIn(
            elector_id=electors_37[10].id,  # Declined optional member
            is_primary=False,
            consent_granted=False,
            personal_issue="Should never be saved",
        ),
    ]
    draft_5 = save_family_members_and_survey(
        db_session,
        visit_id=started.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        payload=FamilyMembersSaveRequest(
            version_lock=started.version_lock,
            members=members_5,
            shared_booth_issues=SharedBoothIssuesIn(
                categories=["Roads", "Water supply"],
                notes="Main road repair needed",
            ),
            family_feedback=FamilyFeedbackIn(
                comments="Good outreach",
                suggestions="Weekly camp",
                follow_up_consent=True,
                contact_phone="9999999999",
            ),
            submit=False,
        ),
    )
    assert draft_5.status == "draft"
    assert len(draft_5.members) == 5


def test_family_survey_10_members_cross_booth_export(db_session: Session):
    booth_37, booth_38, _booth_99, surveyor, electors_37, e38, _e99 = _seed_family_fixture(
        db_session, elector_count=12
    )
    auth_booths = {booth_37.id, booth_38.id}
    started = start_family_interview(
        db_session,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        primary_elector_id=electors_37[0].id,
        consent_granted=True,
    )
    members_10 = [
        FamilyMemberIn(
            elector_id=electors_37[0].id,
            is_primary=True,
            consent_granted=True,
            family_connection="Self",
            colour_grade="green",
            personal_issue="Job needed",
            personal_issue_category="Employment / Livelihood",
        ),
        FamilyMemberIn(
            elector_id=e38.id,
            is_primary=False,
            consent_granted=True,
            family_connection="Brother / Sister",
            colour_grade="green",
        ),
    ] + [
        FamilyMemberIn(
            elector_id=electors_37[idx].id,
            is_primary=False,
            consent_granted=True,
            family_connection="Other",
            colour_grade="green" if idx % 2 == 0 else "yellow",
        )
        for idx in range(1, 9)
    ]
    # Add a neutral public-service question to verify Response & ResponseSelectedOption persistence
    q_service = Question(
        survey_version_id=started.survey_version_id,
        question_key=f"water_supply_{uuid4().hex[:6]}",
        prompt_text="Primary water issue",
        question_type="single_choice",
        visit_stage="visit_1",
        is_required=False,
        display_order=99,
    )
    db_session.add(q_service)
    db_session.flush()
    opt_water = QuestionOption(
        question_id=q_service.id,
        option_code="low_pressure",
        option_label="Low pressure",
        display_order=1,
    )
    db_session.add(opt_water)
    db_session.flush()

    # Reject answers targeting a non-consenting participant
    with pytest.raises(AppError) as exc_non_consent_ans:
        save_family_members_and_survey(
            db_session,
            visit_id=started.visit_id,
            field_worker_id=surveyor.id,
            authorized_booths=auth_booths,
            payload=FamilyMembersSaveRequest(
                version_lock=started.version_lock,
                members=members_10,
                answers=[
                    FamilyAnswerIn(
                        question_id=q_service.id,
                        elector_id=electors_37[11].id,
                        option_ids=[opt_water.id],
                    )
                ],
            ),
        )
    assert exc_non_consent_ans.value.code == "NON_CONSENTING_PARTICIPANT_ANSWER"

    idem_key = f"fam-test-{uuid4().hex}"
    submitted = save_family_members_and_survey(
        db_session,
        visit_id=started.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        payload=FamilyMembersSaveRequest(
            version_lock=started.version_lock,
            members=members_10,
            answers=[
                FamilyAnswerIn(
                    question_id=q_service.id,
                    elector_id=electors_37[0].id,
                    option_ids=[opt_water.id],
                ),
                FamilyAnswerIn(
                    question_id=q_service.id,
                    elector_id=None,
                    text_value="Household drain cleaning needed",
                ),
            ],
            shared_booth_issues=SharedBoothIssuesIn(
                categories=["Roads", "Water supply"],
                notes="Main road repair needed",
            ),
            family_feedback=FamilyFeedbackIn(
                comments="Good outreach",
                suggestions="Weekly camp",
                follow_up_consent=True,
                contact_phone="9999999999",
            ),
            submit=True,
        ),
        idempotency_key=idem_key,
    )
    assert submitted.status == "submitted"
    assert len(submitted.members) == 10
    assert len(submitted.answers) == 2
    assert db_session.query(Response).filter(Response.visit_id == submitted.visit_id).count() == 2

    # List my family surveys
    summaries = list_my_family_surveys(
        db_session, field_worker_id=surveyor.id, authorized_booths=auth_booths
    )
    assert len(summaries) == 1
    assert summaries[0].member_count == 10

    # Report + Excel export produces 1 row per consenting family member (10 rows) with all 9 voter-level columns
    report = query_family_survey_report(
        db_session, authorized_booth_ids=auth_booths, booth_id=booth_37.id
    )
    assert report.total_families == 1
    assert report.total_rows == 10
    xlsx = build_family_surveys_excel(report)
    wb = load_workbook(BytesIO(xlsx))
    ws = wb.active
    assert ws.title == "Family Survey Register"
    assert ws.max_row == 11  # 1 header + 10 member rows
    assert ws.max_column == 9
    assert [ws.cell(row=1, column=i).value for i in range(1, 10)] == [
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

    # Cross-booth member (e38) keeps its own member_booth_code (booth_38.code)
    cross_rows = [r for r in report.rows if r.serial_number == e38.serial_number]
    assert len(cross_rows) == 1
    assert cross_rows[0].booth_code == booth_37.code
    assert cross_rows[0].member_booth_code == booth_38.code

    # Resumed/read detail preserves all saved information including answers
    detail = get_family_survey_detail(
        db_session,
        visit_id=submitted.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
    )
    assert detail.status == "submitted"
    assert len(detail.members) == 10
    assert len(detail.answers) == 2


def test_family_survey_idempotent_retry_and_conflicts(db_session: Session):
    booth_37, booth_38, _booth_99, surveyor, electors_37, _e38, e99 = _seed_family_fixture(
        db_session, elector_count=4
    )
    auth_booths = {booth_37.id, booth_38.id}
    started = start_family_interview(
        db_session,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        primary_elector_id=electors_37[0].id,
        consent_granted=True,
    )
    members_2 = [
        FamilyMemberIn(
            elector_id=electors_37[0].id,
            is_primary=True,
            consent_granted=True,
            colour_grade="green",
        ),
        FamilyMemberIn(
            elector_id=electors_37[1].id,
            is_primary=False,
            consent_granted=True,
            colour_grade="yellow",
        ),
    ]
    idem_key = f"fam-test-{uuid4().hex}"
    submitted = save_family_members_and_survey(
        db_session,
        visit_id=started.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        payload=FamilyMembersSaveRequest(
            version_lock=started.version_lock,
            members=members_2,
            submit=True,
        ),
        idempotency_key=idem_key,
    )

    # Idempotent retry returns the same submitted detail
    retried = save_family_members_and_survey(
        db_session,
        visit_id=started.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        payload=FamilyMembersSaveRequest(
            version_lock=submitted.version_lock,
            members=members_2,
            submit=True,
        ),
        idempotency_key=idem_key,
    )
    assert retried.visit_id == submitted.visit_id

    # Duplicate submitted prevention
    with pytest.raises(AppError) as exc_sub:
        start_family_interview(
            db_session,
            field_worker_id=surveyor.id,
            authorized_booths=auth_booths,
            primary_elector_id=electors_37[1].id,
            consent_granted=True,
        )
    assert exc_sub.value.code == "ELECTOR_ALREADY_SUBMITTED"

    # Unauthorised booth rejection
    with pytest.raises(AppError) as exc_unauth:
        start_family_interview(
            db_session,
            field_worker_id=surveyor.id,
            authorized_booths=auth_booths,
            primary_elector_id=e99.id,
            consent_granted=True,
        )
    assert exc_unauth.value.status_code == 403


def test_primary_only_partial_submission_and_consent_declined(db_session: Session):
    booth_37, _b38, _b99, surveyor, electors_37, _e38, _e99 = _seed_family_fixture(db_session)
    auth_booths = {booth_37.id}

    # Consent declined does NOT create HouseholdReference, Assignment, ConsentDisposition, Visit, or VisitElector
    refs_before = (
        db_session.query(HouseholdReference)
        .filter(HouseholdReference.created_by == surveyor.id)
        .count()
    )
    assign_before = (
        db_session.query(Assignment).filter(Assignment.field_worker_id == surveyor.id).count()
    )
    disp_before = (
        db_session.query(ConsentDisposition)
        .filter(ConsentDisposition.field_worker_id == surveyor.id)
        .count()
    )
    with pytest.raises(AppError) as exc_declined:
        start_family_interview(
            db_session,
            field_worker_id=surveyor.id,
            authorized_booths=auth_booths,
            primary_elector_id=electors_37[0].id,
            consent_granted=False,
        )
    assert exc_declined.value.code == "CONSENT_DECLINED"
    assert (
        db_session.query(HouseholdReference)
        .filter(HouseholdReference.created_by == surveyor.id)
        .count()
        == refs_before
    )
    assert (
        db_session.query(Assignment).filter(Assignment.field_worker_id == surveyor.id).count()
        == assign_before
    )
    assert (
        db_session.query(ConsentDisposition)
        .filter(ConsentDisposition.field_worker_id == surveyor.id)
        .count()
        == disp_before
    )
    assert db_session.query(Visit).filter(Visit.field_worker_id == surveyor.id).count() == 0
    assert db_session.query(VisitElector).count() == 0

    # Primary-only interview with zero additional members & all optional fields blank submits cleanly
    started = start_family_interview(
        db_session,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        primary_elector_id=electors_37[0].id,
        consent_granted=True,
    )
    submitted = save_family_members_and_survey(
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
                    colour_grade="not_recorded",
                )
            ],
            submit=True,
        ),
    )
    assert submitted.status == "submitted"
    assert len(submitted.members) == 1


def test_duplicate_member_rejected_in_same_family(db_session: Session):
    booth_37, _b38, _b99, surveyor, electors_37, _e38, _e99 = _seed_family_fixture(db_session)
    started = start_family_interview(
        db_session,
        field_worker_id=surveyor.id,
        authorized_booths={booth_37.id},
        primary_elector_id=electors_37[0].id,
        consent_granted=True,
    )
    with pytest.raises(AppError) as exc:
        save_family_members_and_survey(
            db_session,
            visit_id=started.visit_id,
            field_worker_id=surveyor.id,
            authorized_booths={booth_37.id},
            payload=FamilyMembersSaveRequest(
                version_lock=started.version_lock,
                members=[
                    FamilyMemberIn(elector_id=electors_37[0].id, is_primary=True),
                    FamilyMemberIn(elector_id=electors_37[0].id, is_primary=False),
                ],
            ),
        )
    assert exc.value.code == "DUPLICATE_FAMILY_MEMBER"


def test_booths_37_to_41_search_normalization_and_booth_42_isolation(db_session: Session):
    const = Constituency(
        code=f"AC-{uuid4().hex[:6]}",
        name="Mandrem Search Test",
        status="active",
    )
    db_session.add(const)
    db_session.flush()

    booths = {}
    for num in (37, 38, 39, 40, 41, 42):
        b = Booth(
            constituency_id=const.id,
            code=f"AC01-0{num}-{uuid4().hex[:4]}",
            display_name=f"Booth {num}",
            status="active",
        )
        db_session.add(b)
        booths[num] = b
    db_session.flush()

    e37 = BoothElector(
        booth_id=booths[37].id,
        serial_number=11,
        full_name="Voter ThirtySeven",
        address="A",
        availability_status="available",
        is_synthetic=True,
    )
    e38 = BoothElector(
        booth_id=booths[38].id,
        serial_number=22,
        full_name="Anthony D'Souza",
        address="B",
        availability_status="available",
        is_synthetic=True,
    )
    e39 = BoothElector(
        booth_id=booths[39].id,
        serial_number=33,
        full_name="Voter ThirtyNine",
        address="C",
        availability_status="available",
        is_synthetic=True,
    )
    e40 = BoothElector(
        booth_id=booths[40].id,
        serial_number=2,
        full_name="Subhadra Shridhar Nhaiginkar",
        address="D",
        availability_status="available",
        is_synthetic=True,
    )
    e41 = BoothElector(
        booth_id=booths[41].id,
        serial_number=410,
        full_name="Voter FortyOne",
        address="E",
        availability_status="available",
        is_synthetic=True,
    )
    e42 = BoothElector(
        booth_id=booths[42].id,
        serial_number=55,
        full_name="Hidden Booth42 Voter",
        address="F",
        availability_status="available",
        is_synthetic=True,
    )
    db_session.add_all([e37, e38, e39, e40, e41, e42])
    db_session.flush()

    auth_37_41 = {booths[37].id, booths[38].id, booths[39].id, booths[40].id, booths[41].id}

    assert any(
        r.elector_id == e37.id
        for r in search_electors_for_family(
            db_session, authorized_booths=auth_37_41, q="ThirtySeven"
        )
    )
    assert any(
        r.elector_id == e38.id
        for r in search_electors_for_family(db_session, authorized_booths=auth_37_41, q="dsouza")
    )
    assert any(
        r.elector_id == e39.id
        for r in search_electors_for_family(
            db_session, authorized_booths=auth_37_41, q="ThirtyNine"
        )
    )
    assert any(
        r.elector_id == e40.id
        for r in search_electors_for_family(
            db_session, authorized_booths=auth_37_41, q="Subhadra Shridhar"
        )
    )
    assert any(
        r.elector_id == e40.id
        for r in search_electors_for_family(db_session, authorized_booths=auth_37_41, q="2")
    )
    assert any(
        r.elector_id == e41.id
        for r in search_electors_for_family(db_session, authorized_booths=auth_37_41, q="41")
    )

    # Booth 42 is outside authorization and must NEVER be returned
    assert (
        search_electors_for_family(db_session, authorized_booths=auth_37_41, q="Hidden Booth42")
        == []
    )
    # Empty scope must return []
    assert search_electors_for_family(db_session, authorized_booths=set(), q="Subhadra") == []
