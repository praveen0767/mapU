from __future__ import annotations

from datetime import UTC, datetime
from io import BytesIO
from uuid import uuid4

import pytest
from openpyxl import load_workbook
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.assignments.models import BoothElector
from mapu_api.modules.consent.models import ConsentVersion
from mapu_api.modules.organisation.models import Booth, Constituency, User
from mapu_api.modules.questionnaires.models import SurveyVersion
from mapu_api.modules.surveys.family_schemas import (
    FamilyFeedbackIn,
    FamilyMemberIn,
    FamilyMembersSaveRequest,
    SharedBoothIssuesIn,
)
from mapu_api.modules.surveys.family_service import (
    build_family_surveys_excel,
    list_my_family_surveys,
    query_family_survey_report,
    save_family_members_and_survey,
    search_electors_for_family,
    start_family_interview,
)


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
    db.flush()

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
        db.add(e)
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
    db.add_all([e38, e99])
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


def test_family_survey_1_5_10_members_independent_grades_and_export(db_session: Session):
    booth_37, booth_38, _booth_99, surveyor, electors_37, e38, e99 = _seed_family_fixture(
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

    # Save draft with 5 members + independent colour grades & personal issues
    members_5 = [
        FamilyMemberIn(
            elector_id=electors_37[0].id,
            is_primary=True,
            family_connection="Self",
            colour_grade="green",
            personal_issue="Job needed",
            personal_issue_category="Employment / Livelihood",
        ),
        FamilyMemberIn(
            elector_id=electors_37[1].id,
            is_primary=False,
            family_connection="Spouse",
            colour_grade="yellow",
            personal_issue="Ration card update",
        ),
        FamilyMemberIn(
            elector_id=electors_37[2].id,
            is_primary=False,
            family_connection="Parent",
            colour_grade="red",
            personal_issue="Pension delay",
        ),
        FamilyMemberIn(
            elector_id=electors_37[3].id,
            is_primary=False,
            family_connection="Child",
            colour_grade="not_recorded",
        ),
        FamilyMemberIn(
            elector_id=e38.id,  # Cross-booth authorized member
            is_primary=False,
            family_connection="Brother / Sister",
            colour_grade="green",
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

    # Expand to 10 members and submit atomically with Idempotency-Key
    members_10 = members_5 + [
        FamilyMemberIn(
            elector_id=electors_37[idx].id,
            is_primary=False,
            family_connection="Other",
            colour_grade="green" if idx % 2 == 0 else "yellow",
        )
        for idx in range(4, 9)
    ]
    idem_key = f"fam-test-{uuid4().hex}"
    submitted = save_family_members_and_survey(
        db_session,
        visit_id=started.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        payload=FamilyMembersSaveRequest(
            version_lock=draft_5.version_lock,
            members=members_10,
            shared_booth_issues=draft_5.shared_booth_issues,
            family_feedback=draft_5.family_feedback,
            submit=True,
        ),
        idempotency_key=idem_key,
    )
    assert submitted.status == "submitted"
    assert len(submitted.members) == 10

    # Idempotent retry returns the same submitted detail
    retried = save_family_members_and_survey(
        db_session,
        visit_id=started.visit_id,
        field_worker_id=surveyor.id,
        authorized_booths=auth_booths,
        payload=FamilyMembersSaveRequest(
            version_lock=submitted.version_lock,
            members=members_10,
            shared_booth_issues=draft_5.shared_booth_issues,
            family_feedback=draft_5.family_feedback,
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

    # List my family surveys
    summaries = list_my_family_surveys(
        db_session, field_worker_id=surveyor.id, authorized_booths=auth_booths
    )
    assert len(summaries) == 1
    assert summaries[0].member_count == 10

    # Report + Excel export produces 1 row per family member (10 rows) with all 14 columns
    report = query_family_survey_report(
        db_session, authorized_booth_ids=auth_booths, booth_id=booth_37.id
    )
    assert report.total_families == 1
    assert report.total_rows == 10
    xlsx = build_family_surveys_excel(report)
    wb = load_workbook(BytesIO(xlsx))
    ws = wb.active
    assert ws.max_row == 11  # 1 header + 10 member rows
    assert ws.max_column == 14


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
