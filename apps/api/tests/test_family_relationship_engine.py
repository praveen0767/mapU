"""Comprehensive tests for the Advanced Family Relationship Mapping Engine."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.assignments.models import BoothElector
from mapu_api.modules.organisation.models import Booth, Constituency, User
from mapu_api.modules.surveys.models import VisitElector
from mapu_api.modules.surveys.relationship_service import (
    classify_relationship_evidence,
    discover_family_relationships,
    normalize_elector_name,
    normalize_house_number,
    revoke_family_relationship,
    verify_family_relationship,
)


def _elector(
    db: Session,
    *,
    booth_id,
    serial: int,
    name: str,
    rel_name: str | None = None,
    rel_type: str | None = None,
    gender: str | None = None,
    age: int | None = 35,
    house_no: str | None = "1A",
    section_name: str | None = "Chawdewada",
) -> BoothElector:
    be = BoothElector(
        booth_id=booth_id,
        serial_number=serial,
        full_name=name,
        relative_name=rel_name,
        relative_type=rel_type,
        gender=gender,
        age=age,
        house_no=house_no,
        section_name=section_name,
        address=f"House {house_no or 'N/A'}, {section_name or 'N/A'}",
        is_synthetic=True,
    )
    db.add(be)
    db.flush()
    return be


def _seed_worker(db: Session) -> User:
    suffix = uuid4().hex[:6]
    user = User(
        email=f"fm-fw-{suffix}@mapu.synthetic.invalid",
        display_name="FM Worker",
        password_hash="not-used-in-unit-test",
        status="active",
    )
    db.add(user)
    db.flush()
    return user


def test_normalization_and_evidence_classification():
    assert normalize_elector_name("O'Brien   D\u2019Souza") == "obrien dsouza"
    assert normalize_house_number("House No 1 / A") == "1a"
    assert normalize_house_number("H.No. 1-a") == "1a"
    assert normalize_house_number("0") == ""
    assert normalize_house_number("N/A") == ""

    ev, _ = classify_relationship_evidence(
        name_match="exact",
        has_explicit_rel_type=False,
        same_house_and_section=True,
        same_house_same_booth_no_section=False,
    )
    assert ev != "STRONG_SOURCE_MATCH"
    assert ev == "SUPPORTED_HOUSEHOLD_MATCH"


def test_family_map_spouse_children_cross_booth_isolation_and_verification(db_session: Session):
    db = db_session
    suffix = uuid4().hex[:6]
    const = Constituency(code=f"AC-FM-{suffix}", name="Family Map Test AC", status="active")
    db.add(const)
    db.flush()

    b40 = Booth(
        constituency_id=const.id,
        code=f"FM01-040-{suffix}",
        display_name="Booth 40",
        status="active",
    )
    b39 = Booth(
        constituency_id=const.id,
        code=f"FM01-039-{suffix}",
        display_name="Booth 39",
        status="active",
    )
    b42 = Booth(
        constituency_id=const.id,
        code=f"FM01-042-{suffix}",
        display_name="Booth 42",
        status="active",
    )
    db.add_all([b40, b39, b42])
    db.flush()

    worker = _seed_worker(db)
    authorized = {b40.id, b39.id}

    father = _elector(
        db,
        booth_id=b40.id,
        serial=10,
        name="Suresh Nhayaginkar",
        rel_name="Bhanudas Nhayaginkar",
        rel_type="Father",
        gender="Male",
        age=70,
        house_no="1A",
        section_name="Chawdewada",
    )
    wife = _elector(
        db,
        booth_id=b40.id,
        serial=11,
        name="Sneha Nhayaginkar",
        rel_name="Suresh Nhayaginkar",
        rel_type="Husband",
        gender="Female",
        age=58,
        house_no="1a",
        section_name="Chawdewada",
    )
    son1 = _elector(
        db,
        booth_id=b40.id,
        serial=14,
        name="Aniket Nhayaginkar",
        rel_name="Suresh Nhayaginkar",
        rel_type="Father",
        gender="Male",
        age=31,
        house_no="1a",
        section_name="Chawdewada",
    )
    daughter_mid_name = _elector(
        db,
        booth_id=b40.id,
        serial=13,
        name="Tanvi Nhayaginkar",
        rel_name="Suresh Bhanudas Nhayaginkar",
        rel_type="Father",
        gender="Female",
        age=33,
        house_no="1a",
        section_name="Chawdewada",
    )
    cross_booth_son = _elector(
        db,
        booth_id=b39.id,
        serial=21,
        name="Rohan Nhayaginkar",
        rel_name="Suresh Nhayaginkar",
        rel_type="Father",
        gender="Male",
        age=28,
        house_no="1A",
        section_name="Chawdewada",
    )
    no_gender_child = _elector(
        db,
        booth_id=b40.id,
        serial=15,
        name="Kiran Nhayaginkar",
        rel_name="Suresh Nhayaginkar",
        rel_type="Father",
        gender=None,
        age=25,
        house_no="1a",
        section_name="Chawdewada",
    )
    missing_rel_type = _elector(
        db,
        booth_id=b40.id,
        serial=16,
        name="Deepak Nhayaginkar",
        rel_name="Suresh Nhayaginkar",
        rel_type=None,
        gender="Male",
        age=29,
        house_no="1a",
        section_name="Chawdewada",
    )
    unrelated_resident = _elector(
        db,
        booth_id=b40.id,
        serial=18,
        name="Vikas Naik",
        rel_name="Ramesh Naik",
        rel_type="Father",
        gender="Male",
        age=40,
        house_no="1A",
        section_name="Chawdewada",
    )
    diff_section_same_house = _elector(
        db,
        booth_id=b40.id,
        serial=19,
        name="Mahesh Sawant",
        rel_name="Prakash Sawant",
        rel_type="Father",
        gender="Male",
        age=44,
        house_no="1A",
        section_name="Other Ward",
    )
    unauth_b42 = _elector(
        db,
        booth_id=b42.id,
        serial=5,
        name="Shadow Nhayaginkar",
        rel_name="Suresh Nhayaginkar",
        rel_type="Father",
        gender="Male",
        age=26,
        house_no="1A",
        section_name="Chawdewada",
    )
    db.flush()

    fmap = discover_family_relationships(
        db,
        authorized_booths=authorized,
        primary_elector_id=father.id,
    )

    spouse_by_id = {c.elector_id: c for c in fmap.possible_spouses}
    child_by_id = {c.elector_id: c for c in fmap.possible_children}
    other_by_id = {c.elector_id: c for c in fmap.other_supported_relationships}
    res_by_id = {c.elector_id: c for c in fmap.household_residents}
    all_ids = set(spouse_by_id) | set(child_by_id) | set(other_by_id) | set(res_by_id)

    # Wife discovered with STRONG_SOURCE_MATCH
    assert wife.id in spouse_by_id
    assert spouse_by_id[wife.id].proposed_relationship == "wife"
    assert spouse_by_id[wife.id].evidence_category == "STRONG_SOURCE_MATCH"

    # Son, middle-name daughter, cross-booth son, and genderless child
    assert son1.id in child_by_id
    assert child_by_id[son1.id].proposed_relationship == "son"
    assert child_by_id[son1.id].evidence_category == "STRONG_SOURCE_MATCH"

    assert daughter_mid_name.id in child_by_id
    assert child_by_id[daughter_mid_name.id].proposed_relationship == "daughter"
    assert child_by_id[daughter_mid_name.id].evidence_category == "SUPPORTED_HOUSEHOLD_MATCH"

    assert cross_booth_son.id in child_by_id
    assert child_by_id[cross_booth_son.id].is_different_booth is True
    assert child_by_id[cross_booth_son.id].booth_code == b39.code

    # Missing gender MUST NOT guess son or daughter
    assert no_gender_child.id in child_by_id
    assert child_by_id[no_gender_child.id].proposed_relationship == "possible_child"

    # Missing relative_type MUST NOT be STRONG_SOURCE_MATCH
    assert missing_rel_type.id in other_by_id
    assert other_by_id[missing_rel_type.id].evidence_category != "STRONG_SOURCE_MATCH"

    # Unrelated resident kept separate
    assert unrelated_resident.id in res_by_id
    assert res_by_id[unrelated_resident.id].evidence_category == "UNVERIFIED_HOUSEHOLD_MEMBER"

    # Different section, primary self, and unauthorized Booth 42 excluded
    assert diff_section_same_house.id not in all_ids
    assert father.id not in all_ids
    assert unauth_b42.id not in all_ids

    # Unauthorized primary rejected
    with pytest.raises(AppError) as exc:
        discover_family_relationships(
            db,
            authorized_booths=authorized,
            primary_elector_id=unauth_b42.id,
        )
    assert exc.value.status_code == 403

    # Self-relationship rejected
    with pytest.raises(AppError) as exc:
        verify_family_relationship(
            db,
            actor_user_id=worker.id,
            authorized_booths=authorized,
            person_a_elector_id=father.id,
            person_b_elector_id=father.id,
            action="confirm",
            proposed_relationship="father",
            confirmed_relationship="father",
        )
    assert exc.value.status_code == 400

    # Confirm wife relationship
    verif = verify_family_relationship(
        db,
        actor_user_id=worker.id,
        authorized_booths=authorized,
        person_a_elector_id=father.id,
        person_b_elector_id=wife.id,
        action="confirm",
        proposed_relationship="wife",
        confirmed_relationship="wife",
        evidence_category="STRONG_SOURCE_MATCH",
    )
    assert verif.verification_status == "confirmed"

    # Dismiss unrelated resident
    dismissed = verify_family_relationship(
        db,
        actor_user_id=worker.id,
        authorized_booths=authorized,
        person_a_elector_id=father.id,
        person_b_elector_id=unrelated_resident.id,
        action="dismiss",
        proposed_relationship="household_member",
        evidence_category="UNVERIFIED_HOUSEHOLD_MEMBER",
    )
    assert dismissed.verification_status == "dismissed"

    # Re-fetch map: wife is confirmed, dismissed resident excluded by default
    fmap2 = discover_family_relationships(
        db,
        authorized_booths=authorized,
        primary_elector_id=father.id,
    )
    assert fmap2.dismissed_count == 1
    assert any(
        c.elector_id == wife.id and c.verification_status == "confirmed"
        for c in fmap2.possible_spouses
    )
    assert all(c.elector_id != unrelated_resident.id for c in fmap2.household_residents)

    # Revoke confirmation
    revoked = revoke_family_relationship(
        db,
        actor_user_id=worker.id,
        authorized_booths=authorized,
        verification_id=verif.id,
    )
    assert revoked.verification_status == "revoked"
    assert revoked.revoked_at is not None

    # Confirming a relationship MUST NOT create VisitElector consent records
    consented_links = db.scalars(
        select(VisitElector).where(
            VisitElector.elector_id == wife.id,
            VisitElector.consent_granted.is_(True),
        )
    ).all()
    assert len(consented_links) == 0


def test_multi_generation_bfs_tree_grandparents_grandchildren_and_pagination(db_session: Session):
    suffix = uuid4().hex[:6]
    const = Constituency(code=f"AC-MG-{suffix}", name="MultiGen Test AC", status="active")
    db_session.add(const)
    db_session.flush()

    b40 = Booth(
        constituency_id=const.id,
        code=f"MG01-040-{suffix}",
        display_name="Booth 40",
        status="active",
    )
    b39 = Booth(
        constituency_id=const.id,
        code=f"MG01-039-{suffix}",
        display_name="Booth 39",
        status="active",
    )
    db_session.add_all([b40, b39])
    db_session.flush()

    authorized = {b40.id, b39.id}

    # Level 1 Parent & Level 2 Grandparent
    grandpa = _elector(
        db_session,
        booth_id=b40.id,
        serial=1,
        name="Bhanudas Nhayaginkar",
        rel_name="Vishnu Nhayaginkar",
        rel_type="Father",
        gender="Male",
        age=92,
        house_no="1A",
        section_name="Chawdewada",
    )
    father = _elector(
        db_session,
        booth_id=b40.id,
        serial=2,
        name="Suresh Nhayaginkar",
        rel_name="Bhanudas Nhayaginkar",
        rel_type="Father",
        gender="Male",
        age=68,
        house_no="1A",
        section_name="Chawdewada",
    )
    # Primary anchor = Aniket (Depth 0)
    aniket = _elector(
        db_session,
        booth_id=b40.id,
        serial=3,
        name="Aniket Nhayaginkar",
        rel_name="Suresh Nhayaginkar",
        rel_type="Father",
        gender="Male",
        age=38,
        house_no="1A",
        section_name="Chawdewada",
    )
    # Sibling of Aniket (shared Father)
    sibling = _elector(
        db_session,
        booth_id=b40.id,
        serial=4,
        name="Tanvi Nhayaginkar",
        rel_name="Suresh Nhayaginkar",
        rel_type="Father",
        gender="Female",
        age=35,
        house_no="1A",
        section_name="Chawdewada",
    )
    # Child of Aniket (Depth 1)
    son = _elector(
        db_session,
        booth_id=b39.id,
        serial=5,
        name="Aarav Nhayaginkar",
        rel_name="Aniket Nhayaginkar",
        rel_type="Father",
        gender="Male",
        age=22,
        house_no="1A",
        section_name="Chawdewada",
    )
    # Grandchild of Aniket via Aarav (Depth 2)
    grandchild = _elector(
        db_session,
        booth_id=b39.id,
        serial=6,
        name="Vivaan Nhayaginkar",
        rel_name="Aarav Nhayaginkar",
        rel_type="Father",
        gender="Male",
        age=19,
        house_no="1A",
        section_name="Chawdewada",
    )
    # Also add 24 household residents in same house/section to verify >20 are returned
    for idx in range(10, 34):
        _elector(
            db_session,
            booth_id=b40.id,
            serial=idx,
            name=f"Resident {idx} Naik",
            rel_name=f"Parent {idx} Naik",
            rel_type="Father",
            gender="Male",
            age=40,
            house_no="1A",
            section_name="Chawdewada",
        )
    db_session.flush()

    fmap = discover_family_relationships(
        db_session,
        authorized_booths=authorized,
        primary_elector_id=aniket.id,
        max_depth=3,
        max_nodes=200,
    )
    assert fmap.tree is not None
    assert fmap.has_more is False
    node_by_id = {n.elector_id: n for n in fmap.tree.nodes}

    # Unique nodes (no duplicates)
    assert len(fmap.tree.nodes) == len(node_by_id)
    assert node_by_id[aniket.id].depth == 0
    assert node_by_id[father.id].depth == 1
    assert node_by_id[sibling.id].depth in (1, 2)
    assert node_by_id[son.id].depth == 1
    assert node_by_id[son.id].booth_code == b39.code
    assert node_by_id[grandpa.id].depth == 2
    assert node_by_id[grandchild.id].depth == 2
    assert node_by_id[grandchild.id].discovery_path == [aniket.id, son.id, grandchild.id]

    # >20 household residents NOT silently truncated
    assert len(fmap.household_residents) == 24

    # Test max_nodes safety limit triggers has_more=True
    limited = discover_family_relationships(
        db_session,
        authorized_booths=authorized,
        primary_elector_id=aniket.id,
        max_depth=3,
        max_nodes=20,
    )
    assert limited.has_more is True
    assert limited.tree is not None
    assert limited.tree.has_more is True
