from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.assignments.models import BoothElector
from mapu_api.modules.organisation.models import Booth, Constituency
from mapu_api.modules.surveys.family_service import get_household_suggestions


def _seed_household_env(db: Session):
    const = Constituency(code=f"AC-HH-{uuid4().hex[:6]}", name="Mandrem HH", status="active")
    db.add(const)
    db.flush()

    b39 = Booth(
        constituency_id=const.id,
        code=f"AC01-039-{uuid4().hex[:4]}",
        display_name="Booth 39",
        status="active",
    )
    b40 = Booth(
        constituency_id=const.id,
        code=f"AC01-040-{uuid4().hex[:4]}",
        display_name="Booth 40",
        status="active",
    )
    b42 = Booth(
        constituency_id=const.id,
        code=f"AC01-042-{uuid4().hex[:4]}",
        display_name="Booth 42",
        status="active",
    )
    db.add_all([b39, b40, b42])
    db.flush()

    primary = BoothElector(
        booth_id=b40.id,
        serial_number=14,
        full_name="Aniket Nhayaginkar",
        relative_name="Shridhar Nhayaginkar",
        house_no="H-101",
        section_name="Chawdewada",
        address="H-101, Chawdewada",
        availability_status="available",
        is_synthetic=True,
    )
    # Match type 1: relative_name == primary.full_name (cross-booth authorized!)
    strong_child = BoothElector(
        booth_id=b39.id,
        serial_number=87,
        full_name="Rohan Nhayaginkar",
        relative_name="Aniket Nhayaginkar",
        house_no="H-202",
        section_name="Madhalawada",
        address="H-202, Madhalawada",
        availability_status="available",
        is_synthetic=True,
    )
    # Match type 1: full_name == primary.relative_name (same booth)
    strong_parent = BoothElector(
        booth_id=b40.id,
        serial_number=10,
        full_name="Shridhar Nhayaginkar",
        relative_name="Vishnu Nhayaginkar",
        house_no="H-101",
        section_name="Chawdewada",
        address="H-101, Chawdewada",
        availability_status="available",
        is_synthetic=True,
    )
    # Match type 2: same house_no + section_name
    same_house_sec = BoothElector(
        booth_id=b40.id,
        serial_number=15,
        full_name="Meera Nhayaginkar",
        relative_name="Other Name",
        house_no=" h-101 ",
        section_name="chawdewada",
        address="H-101, Chawdewada",
        availability_status="available",
        is_synthetic=True,
    )
    # Weak house-only (different section) — must NOT be included
    weak_house_only = BoothElector(
        booth_id=b40.id,
        serial_number=99,
        full_name="Unrelated Person",
        relative_name="Someone Else",
        house_no="H-101",
        section_name="Different Section",
        address="H-101, Different Section",
        availability_status="available",
        is_synthetic=True,
    )
    # Unauthorised booth 42 — must NEVER be returned
    unauth_b42 = BoothElector(
        booth_id=b42.id,
        serial_number=5,
        full_name="Hidden Relative",
        relative_name="Aniket Nhayaginkar",
        house_no="H-101",
        section_name="Chawdewada",
        address="H-101, Chawdewada",
        availability_status="available",
        is_synthetic=True,
    )
    db.add_all([primary, strong_child, strong_parent, same_house_sec, weak_house_only, unauth_b42])
    db.flush()
    return (
        b39,
        b40,
        b42,
        primary,
        strong_child,
        strong_parent,
        same_house_sec,
        weak_house_only,
        unauth_b42,
    )


def test_household_suggestions_matching_ranking_and_isolation(db_session: Session):
    b39, b40, _b42, primary, strong_child, strong_parent, same_house_sec, weak_only, unauth_b42 = (
        _seed_household_env(db_session)
    )
    auth_booths = {b39.id, b40.id}

    results = get_household_suggestions(
        db_session,
        authorized_booths=auth_booths,
        elector_id=primary.id,
        limit=10,
    )
    ids = [r.elector_id for r in results]

    # Primary excluded
    assert primary.id not in ids
    # Unauthorized booth 42 excluded
    assert unauth_b42.id not in ids
    # Weak house-only excluded
    assert weak_only.id not in ids
    # No duplicates
    assert len(ids) == len(set(ids))

    by_id = {r.elector_id: r for r in results}
    assert strong_parent.id in by_id
    assert by_id[strong_parent.id].match_type == "STRONG_ROLL_RELATIONSHIP_MATCH"
    assert by_id[strong_parent.id].is_different_booth is False

    assert strong_child.id in by_id
    assert by_id[strong_child.id].match_type == "STRONG_ROLL_RELATIONSHIP_MATCH"
    assert by_id[strong_child.id].booth_id == b39.id
    assert by_id[strong_child.id].is_different_booth is True

    assert same_house_sec.id in by_id
    assert by_id[same_house_sec.id].match_type == "POSSIBLE_SAME_HOUSEHOLD"


def test_household_suggestions_rejects_unauthorized_primary(db_session: Session):
    _b39, _b40, _b42, _p, _sc, _sp, _shs, _wo, unauth_b42 = _seed_household_env(db_session)
    with pytest.raises(AppError) as exc:
        get_household_suggestions(
            db_session,
            authorized_booths=set(),
            elector_id=unauth_b42.id,
        )
    assert exc.value.status_code == 403
