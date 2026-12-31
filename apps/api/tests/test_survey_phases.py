from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from mapu_api.core.config import settings
from mapu_api.core.errors import AppError
from mapu_api.modules.access_control.dependencies import get_authorized_booth_ids
from mapu_api.modules.access_control.policy import ROLE_FIELD_WORKER
from mapu_api.modules.assignments.models import (
    BoothDailyAssignment,
    BoothElector,
    SurveyPhaseBooth,
)
from mapu_api.modules.assignments.phases_schemas import SurveyPhaseCreateRequest
from mapu_api.modules.assignments.phases_service import (
    add_phase_booths,
    complete_phase_booth,
    create_phase,
    get_phase_detail,
    list_surveyor_active_phases,
    remove_phase_booth,
    remove_phase_surveyor,
    transition_phase_status,
    update_phase_schedule,
)
from mapu_api.modules.consent.models import ConsentVersion
from mapu_api.modules.identity.dependencies import AuthContext
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    Role,
    User,
    UserRole,
)
from mapu_api.modules.questionnaires.models import SurveyVersion
from mapu_api.modules.surveys.family_schemas import FamilyMemberIn, FamilyMembersSaveRequest
from mapu_api.modules.surveys.family_service import (
    save_family_members_and_survey,
    search_electors_for_family,
    start_family_interview,
)


def _seed_phase_env(db: Session):
    now = datetime.now(UTC)
    if db.get(Role, ROLE_FIELD_WORKER) is None:
        db.add(Role(code=ROLE_FIELD_WORKER, description="Field Worker"))
        db.flush()

    const = Constituency(code=f"AC-PH-{uuid4().hex[:6]}", name="Mandrem Phase", status="active")
    db.add(const)
    db.flush()

    booths = {}
    electors = {}
    for num in (37, 38, 39, 40, 41, 42):
        b = Booth(
            constituency_id=const.id,
            code=f"AC01-0{num}-{uuid4().hex[:4]}",
            display_name=f"Booth {num}",
            status="active",
        )
        db.add(b)
        db.flush()
        booths[num] = b
        e = BoothElector(
            booth_id=b.id,
            serial_number=num * 10 + 1,
            full_name=f"Phase Voter {num}",
            address=f"Addr {num}",
            availability_status="available",
            is_synthetic=True,
        )
        db.add(e)
        db.flush()
        electors[num] = e

    admin = User(username=f"adm-{uuid4().hex[:6]}", display_name="Admin User", status="active")
    worker = User(username=f"fw-{uuid4().hex[:6]}", display_name="Shmiksha Test", status="active")
    db.add_all([admin, worker])
    db.flush()
    db.add(UserRole(user_id=worker.id, role_code=ROLE_FIELD_WORKER, assigned_by=admin.id))

    consent = db.query(ConsentVersion).filter(ConsentVersion.is_active.is_(True)).first()
    if consent is None:
        consent = ConsentVersion(
            version=f"v-{uuid4().hex[:6]}",
            locale="en",
            title="Consent",
            notice_text="Text",
            content_hash=uuid4().hex,
            is_active=True,
            approved_at=now,
        )
        db.add(consent)

    sv = db.query(SurveyVersion).filter(SurveyVersion.status == "published").first()
    if sv is None:
        sv = SurveyVersion(
            code=f"PH-SV-{uuid4().hex[:4]}",
            version_number=1,
            title="Phase Survey",
            status="published",
            created_by=admin.id,
            published_by=admin.id,
            published_at=now,
        )
        db.add(sv)
    db.flush()

    auth = AuthContext(
        user=worker,
        session=None,  # type: ignore[arg-type]
        roles={ROLE_FIELD_WORKER},
        permissions=set(),
        scopes=[],
        raw_scopes=[],
        mfa_enabled=False,
    )
    return admin, worker, auth, const, booths, electors


def test_phase_lifecycle_scope_and_cross_booth_credit(db_session: Session):
    admin, worker, auth, const, booths, electors = _seed_phase_env(db_session)

    # Create a completed historical daily assignment for Booth 37 — must be preserved, NOT grant access
    hist_daily = BoothDailyAssignment(
        assignment_date=date(2026, 12, 24),
        booth_id=booths[37].id,
        field_worker_id=worker.id,
        assigned_by=admin.id,
        status="completed",
    )
    db_session.add(hist_daily)
    db_session.flush()
    assert get_authorized_booth_ids(db_session, auth) == set()

    # Create PHASE-01 with booths 37-41 and past planned dates (must still work when active!)
    phase = create_phase(
        db_session,
        actor_user_id=admin.id,
        payload=SurveyPhaseCreateRequest(
            code=f"PHASE-01-{uuid4().hex[:4]}",
            name="Mandrem Field Survey",
            constituency_id=const.id,
            planned_start_date=date(2026, 1, 1),
            target_completion_date=date(2026, 1, 2),
            booth_ids=[booths[n].id for n in (37, 38, 39, 40, 41)],
            field_worker_ids=[worker.id],
        ),
    )
    # Draft phase does NOT grant access yet
    assert phase.total_booths == 5
    assert get_authorized_booth_ids(db_session, auth) == set()

    # Activate phase -> grants access to all 5 booths immediately
    active = transition_phase_status(
        db_session, actor_user_id=admin.id, phase_id=phase.id, target_status="active"
    )
    assert active.status == "active"
    effective = get_authorized_booth_ids(db_session, auth)
    assert effective == {booths[n].id for n in (37, 38, 39, 40, 41)}
    assert booths[42].id not in effective

    # Search works across all 5 booths; Booth 42 is isolated
    for num in (37, 38, 39, 40, 41):
        res = search_electors_for_family(
            db_session, authorized_booths=effective, q=f"Phase Voter {num}"
        )
        assert any(r.elector_id == electors[num].id for r in res)
    assert (
        search_electors_for_family(db_session, authorized_booths=effective, q="Phase Voter 42")
        == []
    )

    # Family interview: primary from Booth 37 + consenting member from Booth 40
    # Credits Booth 40 member to Booth 40, NOT Booth 37!
    started = start_family_interview(
        db_session,
        field_worker_id=worker.id,
        authorized_booths=effective,
        primary_elector_id=electors[37].id,
        consent_granted=True,
    )
    # Draft must NOT count toward completed_unique_voters
    mid_detail = get_phase_detail(db_session, phase_id=phase.id)
    assert mid_detail.completed_unique_voters == 0

    save_family_members_and_survey(
        db_session,
        visit_id=started.visit_id,
        field_worker_id=worker.id,
        authorized_booths=effective,
        payload=FamilyMembersSaveRequest(
            version_lock=started.version_lock,
            members=[
                FamilyMemberIn(elector_id=electors[37].id, is_primary=True, consent_granted=True),
                FamilyMemberIn(elector_id=electors[40].id, is_primary=False, consent_granted=True),
            ],
            submit=True,
        ),
    )
    after_detail = get_phase_detail(db_session, phase_id=phase.id)
    by_booth = {b.booth_id: b for b in after_detail.booths}
    assert by_booth[booths[37].id].completed_unique_voters == 1
    assert by_booth[booths[40].id].completed_unique_voters == 1
    assert by_booth[booths[38].id].completed_unique_voters == 0

    # Admin finalizes Booth 37
    finalized = complete_phase_booth(
        db_session,
        actor_user_id=admin.id,
        phase_id=phase.id,
        booth_id=booths[37].id,
        reason="Coverage reviewed",
    )
    assert finalized.completed_booths == 1
    assert (
        db_session.query(SurveyPhaseBooth)
        .filter(
            SurveyPhaseBooth.phase_id == phase.id,
            SurveyPhaseBooth.booth_id == booths[37].id,
        )
        .one()
        .status
        == "completed"
    )

    # Add Booth 42 -> expands scope; Remove Booth 42 -> revokes scope
    add_phase_booths(
        db_session, actor_user_id=admin.id, phase_id=phase.id, booth_ids=[booths[42].id]
    )
    assert booths[42].id in get_authorized_booth_ids(db_session, auth)
    remove_phase_booth(
        db_session, actor_user_id=admin.id, phase_id=phase.id, booth_id=booths[42].id
    )
    assert booths[42].id not in get_authorized_booth_ids(db_session, auth)

    # Pause phase -> revokes active access; Resume -> restores
    transition_phase_status(
        db_session, actor_user_id=admin.id, phase_id=phase.id, target_status="paused"
    )
    assert get_authorized_booth_ids(db_session, auth) == set()
    transition_phase_status(
        db_session, actor_user_id=admin.id, phase_id=phase.id, target_status="active"
    )
    assert len(list_surveyor_active_phases(db_session, field_worker_id=worker.id)) == 1

    # Remove surveyor -> revokes phase access
    remove_phase_surveyor(
        db_session,
        actor_user_id=admin.id,
        phase_id=phase.id,
        field_worker_id=worker.id,
    )
    assert get_authorized_booth_ids(db_session, auth) == set()

    # Historical daily assignment row is STILL preserved!
    assert db_session.get(BoothDailyAssignment, hist_daily.id) is not None

    # Complete phase -> locks further edits
    transition_phase_status(
        db_session,
        actor_user_id=admin.id,
        phase_id=phase.id,
        target_status="completed",
        reason="All booths finalized",
    )
    with pytest.raises(AppError) as exc_locked:
        add_phase_booths(
            db_session, actor_user_id=admin.id, phase_id=phase.id, booth_ids=[booths[42].id]
        )
    assert exc_locked.value.code == "PHASE_LOCKED"


def test_update_phase_schedule_extend_and_validation(db_session: Session):
    admin, worker, _auth, const, booths, _electors = _seed_phase_env(db_session)
    phase = create_phase(
        db_session,
        actor_user_id=admin.id,
        payload=SurveyPhaseCreateRequest(
            code="PHASE-EXT-1",
            name="Extendable Phase",
            constituency_id=const.id,
            planned_start_date=date(2026, 12, 31),
            target_completion_date=date(2026, 12, 31),
            booth_ids=[booths[37].id],
            field_worker_ids=[worker.id],
        ),
    )
    transition_phase_status(
        db_session,
        actor_user_id=admin.id,
        phase_id=phase.id,
        target_status="active",
    )

    extended = update_phase_schedule(
        db_session,
        actor_user_id=admin.id,
        phase_id=phase.id,
        planned_start_date=date(2026, 12, 31),
        target_completion_date=date(2027, 1, 3),
        reason="Booth 37 needs extra days",
    )
    assert extended.planned_start_date == date(2026, 12, 31)
    assert extended.target_completion_date == date(2027, 1, 3)

    with pytest.raises(AppError) as exc_range:
        update_phase_schedule(
            db_session,
            actor_user_id=admin.id,
            phase_id=phase.id,
            planned_start_date=date(2027, 1, 5),
            target_completion_date=date(2027, 1, 2),
        )
    assert exc_range.value.code == "INVALID_DATE_RANGE"

    transition_phase_status(
        db_session,
        actor_user_id=admin.id,
        phase_id=phase.id,
        target_status="completed",
    )
    with pytest.raises(AppError) as exc_locked:
        update_phase_schedule(
            db_session,
            actor_user_id=admin.id,
            phase_id=phase.id,
            planned_start_date=date(2026, 12, 31),
            target_completion_date=date(2027, 1, 10),
        )
    assert exc_locked.value.code == "PHASE_LOCKED"


def test_evidence_uploads_enabled_setting_default_and_override(monkeypatch):
    assert hasattr(settings, "evidence_uploads_enabled")
    assert settings.evidence_uploads_enabled is True
    monkeypatch.setattr(settings, "evidence_uploads_enabled", False)
    assert settings.evidence_uploads_enabled is False
