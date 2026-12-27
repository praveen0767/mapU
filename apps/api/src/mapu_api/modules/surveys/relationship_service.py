"""Evidence-based Family Relationship Mapping Engine.

Discovers possible spouse, children, parents, siblings, and household residents
from authorized BoothElector master records without mutating voter data or
assuming unverified matches are confirmed relationships or survey consent.
"""

from __future__ import annotations

import re
import unicodedata
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.assignments.formatting import (
    format_short_booth_address,
    format_short_elector_address,
    format_voter_name,
)
from mapu_api.modules.assignments.models import BoothElector
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.organisation.models import Booth, utc_now
from mapu_api.modules.surveys.family_schemas import (
    ConfirmedRelationshipType,
    EvidenceCategory,
    FamilyMapCandidateOut,
    FamilyMapOut,
    FamilyMapPrimaryOut,
    ProposedRelationshipType,
    RelationshipVerificationOut,
    RelationshipVerificationStatus,
)
from mapu_api.modules.surveys.models import (
    ElectorRelationshipVerification,
    Visit,
    VisitElector,
)

_HOUSE_PREFIX_RE = re.compile(r"^(?:house\s*no\.?|h\.?\s*no\.?|flat\s*no\.?)\s*", re.IGNORECASE)
_PLACEHOLDER_HOUSES = frozenset({"", "0", "na", "none", "nil", "null", "-"})

_REL_LABELS: dict[str, str] = {
    "wife": "Possible Wife",
    "husband": "Possible Husband",
    "possible_spouse": "Possible Spouse",
    "son": "Possible Son",
    "daughter": "Possible Daughter",
    "possible_child": "Possible Child",
    "father": "Possible Father",
    "mother": "Possible Mother",
    "possible_parent": "Possible Parent",
    "brother": "Possible Brother",
    "sister": "Possible Sister",
    "possible_sibling": "Possible Sibling",
    "possible_relative": "Possible Relative",
    "household_member": "Household Resident",
}

_EVIDENCE_RANK: dict[EvidenceCategory, int] = {
    "STRONG_SOURCE_MATCH": 0,
    "SUPPORTED_HOUSEHOLD_MATCH": 1,
    "POSSIBLE_MATCH": 2,
    "UNVERIFIED_HOUSEHOLD_MEMBER": 3,
}


def normalize_elector_name(value: str | None) -> str:
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    text = text.replace("'", "").replace("\u2019", "")
    cleaned = "".join(ch if ch.isalnum() else " " for ch in text)
    return " ".join(cleaned.split())


def normalize_house_number(value: str | None) -> str:
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).strip()
    text = _HOUSE_PREFIX_RE.sub("", text)
    norm = re.sub(r"[^a-z0-9]", "", text.casefold())
    if norm in _PLACEHOLDER_HOUSES:
        return ""
    return norm


def _normalize_section(value: str | None) -> str:
    return normalize_elector_name(value)


def _normalize_gender(value: str | None) -> str | None:
    if not value:
        return None
    g = value.strip().casefold()
    if g in ("male", "m"):
        return "male"
    if g in ("female", "f"):
        return "female"
    return None


def _normalize_rel_type(value: str | None) -> str | None:
    if not value:
        return None
    rt = value.strip().casefold()
    if rt in ("father", "husband", "mother", "wife", "other"):
        return rt
    return None


def names_token_match(a: str, b: str) -> str | None:
    """Return 'exact', 'token_subset', or None for two normalized names."""
    if not a or not b:
        return None
    if a == b:
        return "exact"
    ta = a.split()
    tb = b.split()
    if len(ta) < 2 or len(tb) < 2:
        return None
    # Conservative token-subset match for middle-name insertion (e.g.
    # "suresh bhanudas nhayaginkar" vs "suresh nhayaginkar"): requires same
    # first and last tokens and one token list to be a strict subset of the other.
    if ta[0] == tb[0] and ta[-1] == tb[-1]:
        sa, sb = set(ta), set(tb)
        if sa.issubset(sb) or sb.issubset(sa):
            return "token_subset"
    return None


def classify_relationship_evidence(
    *,
    name_match: str | None,
    has_explicit_rel_type: bool,
    same_house_and_section: bool,
    same_house_same_booth_no_section: bool,
) -> tuple[EvidenceCategory, str]:
    household_ok = same_house_and_section or same_house_same_booth_no_section
    if name_match == "exact" and has_explicit_rel_type:
        if household_ok:
            return (
                "STRONG_SOURCE_MATCH",
                "Exact normalized relative-name match with explicit electoral-roll relationship type and matching household/section.",
            )
        return (
            "STRONG_SOURCE_MATCH",
            "Exact normalized relative-name match with explicit electoral-roll relationship type (different or missing house/section).",
        )
    if name_match == "token_subset" and has_explicit_rel_type and household_ok:
        return (
            "SUPPORTED_HOUSEHOLD_MATCH",
            "First and last name tokens match with explicit relationship type and matching household/section (middle-name variation).",
        )
    if name_match == "exact" and not has_explicit_rel_type:
        if household_ok:
            return (
                "SUPPORTED_HOUSEHOLD_MATCH",
                "Exact normalized relative-name match with matching household/section, but electoral-roll relationship type is missing.",
            )
        return (
            "POSSIBLE_MATCH",
            "Exact normalized relative-name match, but electoral-roll relationship type is missing.",
        )
    if name_match == "token_subset" and has_explicit_rel_type:
        return (
            "POSSIBLE_MATCH",
            "Partial name match (first/last token match with middle-name variation) and explicit relationship type; verify carefully.",
        )
    if household_ok:
        return (
            "UNVERIFIED_HOUSEHOLD_MEMBER",
            "Shares normalized house number and section without a direct electoral-roll relationship-name match.",
        )
    return (
        "POSSIBLE_MATCH",
        "Potential link requires manual surveyor verification.",
    )


def _child_label(gender: str | None) -> ProposedRelationshipType:
    if gender == "male":
        return "son"
    if gender == "female":
        return "daughter"
    return "possible_child"


def _spouse_label(gender: str | None) -> ProposedRelationshipType:
    if gender == "female":
        return "wife"
    if gender == "male":
        return "husband"
    return "possible_spouse"


def _sibling_label(gender: str | None) -> ProposedRelationshipType:
    if gender == "male":
        return "brother"
    if gender == "female":
        return "sister"
    return "possible_sibling"


def _fetch_candidate_pool(
    db: Session,
    *,
    authorized_booths: set[UUID],
    exclude_id: UUID,
    name_tokens: set[str],
    house_nos: set[str],
    pool_limit: int = 300,
) -> list[tuple[BoothElector, Booth]]:
    conds = []
    norm_sql_name = func.replace(func.lower(BoothElector.full_name), "'", "")
    norm_sql_rel = func.replace(func.lower(func.coalesce(BoothElector.relative_name, "")), "'", "")
    for tok in sorted(name_tokens):
        if len(tok) >= 3:
            conds.append(norm_sql_rel.ilike(f"%{tok}%"))
            conds.append(norm_sql_name.ilike(f"%{tok}%"))
    if house_nos:
        norm_sql_house = func.regexp_replace(
            func.regexp_replace(
                func.lower(func.coalesce(BoothElector.house_no, "")),
                r"^(house\s*no\.?|h\.?\s*no\.?|flat\s*no\.?)\s*",
                "",
                "i",
            ),
            r"[^a-z0-9]",
            "",
            "g",
        )
        conds.append(norm_sql_house.in_(sorted(house_nos)))
    if not conds:
        return []
    return list(
        db.execute(
            select(BoothElector, Booth)
            .join(Booth, Booth.id == BoothElector.booth_id)
            .where(
                BoothElector.booth_id.in_(authorized_booths),
                BoothElector.id != exclude_id,
                or_(*conds),
            )
            .limit(pool_limit)
        ).all()
    )


def _household_flags(
    *,
    p_house: str,
    p_section: str,
    p_booth_id: UUID,
    c_house: str,
    c_section: str,
    c_booth_id: UUID,
) -> tuple[bool, bool]:
    if not p_house or not c_house or p_house != c_house:
        return False, False
    if p_section and c_section and p_section == c_section:
        return True, False
    if not p_section and not c_section and p_booth_id == c_booth_id:
        return False, True
    return False, False


def _make_candidate_out(
    *,
    be: BoothElector,
    booth: Booth,
    primary_booth_id: UUID,
    proposed: ProposedRelationshipType,
    evidence_category: EvidenceCategory,
    evidence_explanation: str,
    reasons: list[str],
    submitted_ids: set[UUID],
    verif_map: dict[UUID, ElectorRelationshipVerification],
    via_elector_id: UUID | None = None,
    via_name: str | None = None,
) -> FamilyMapCandidateOut:
    verif = verif_map.get(be.id)
    v_status: RelationshipVerificationStatus = "unverified"
    confirmed_rel: ConfirmedRelationshipType | None = None
    verified_at = None
    verif_id = None
    if verif is not None:
        verif_id = verif.id
        v_status = verif.verification_status  # type: ignore[assignment]
        confirmed_rel = verif.confirmed_relationship  # type: ignore[assignment]
        verified_at = verif.verified_at
    return FamilyMapCandidateOut(
        elector_id=be.id,
        full_name=format_voter_name(be.full_name) or be.full_name,
        relative_name=format_voter_name(be.relative_name) if be.relative_name else None,
        relative_type=be.relative_type,
        gender=be.gender,
        age=be.age,
        serial_number=be.serial_number,
        booth_id=booth.id,
        booth_code=booth.code,
        booth_short=format_short_booth_address(
            booth_code=booth.code, booth_name=booth.display_name
        ),
        house_no=be.house_no,
        section_name=be.section_name,
        short_address=format_short_elector_address(
            house_no=be.house_no,
            section_name=be.section_name,
            full_address=be.address,
        ),
        proposed_relationship=proposed,
        relationship_label=_REL_LABELS.get(proposed, proposed.replace("_", " ").title()),
        evidence_category=evidence_category,
        evidence_explanation=evidence_explanation,
        match_reasons=reasons,
        via_elector_id=via_elector_id,
        via_name=via_name,
        already_submitted=be.id in submitted_ids,
        is_different_booth=booth.id != primary_booth_id,
        verification_id=verif_id,
        verification_status=v_status,
        confirmed_relationship=confirmed_rel,
        verified_at=verified_at,
    )


def _sort_candidates(items: list[FamilyMapCandidateOut]) -> list[FamilyMapCandidateOut]:
    return sorted(
        items,
        key=lambda c: (
            0 if c.verification_status in ("confirmed", "corrected") else 1,
            _EVIDENCE_RANK[c.evidence_category],
            1 if c.is_different_booth else 0,
            c.serial_number,
        ),
    )


def discover_family_relationships(
    db: Session,
    *,
    authorized_booths: set[UUID],
    primary_elector_id: UUID,
    limit_per_group: int = 20,
    include_dismissed: bool = False,
) -> FamilyMapOut:
    primary = db.get(BoothElector, primary_elector_id)
    if primary is None:
        raise AppError(404, "ELECTOR_NOT_FOUND", "Primary voter not found.")
    if primary.booth_id not in authorized_booths:
        raise AppError(403, "FORBIDDEN", "Voter booth is outside your authorised geographic scope.")
    primary_booth = db.get(Booth, primary.booth_id)
    if primary_booth is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Primary voter booth not found.")

    safe_limit = max(1, min(limit_per_group, 30))
    p_name = normalize_elector_name(primary.full_name)
    p_rel = normalize_elector_name(primary.relative_name)
    p_rel_type = _normalize_rel_type(primary.relative_type)
    p_house = normalize_house_number(primary.house_no)
    p_section = _normalize_section(primary.section_name)

    name_tokens: set[str] = set()
    if p_name:
        name_tokens.add(p_name.split()[0])
    if p_rel:
        name_tokens.add(p_rel.split()[0])
    house_nos: set[str] = {p_house} if p_house else set()

    pool = _fetch_candidate_pool(
        db,
        authorized_booths=authorized_booths,
        exclude_id=primary.id,
        name_tokens=name_tokens,
        house_nos=house_nos,
        pool_limit=300,
    )

    cand_ids = list({be.id for be, _ in pool})
    submitted_ids: set[UUID] = set()
    verif_map: dict[UUID, ElectorRelationshipVerification] = {}
    if cand_ids:
        submitted_ids = set(
            db.scalars(
                select(VisitElector.elector_id)
                .join(Visit, Visit.id == VisitElector.visit_id)
                .where(
                    VisitElector.elector_id.in_(cand_ids),
                    VisitElector.consent_granted.is_(True),
                    Visit.status == "submitted",
                )
            )
        )
        verifs = list(
            db.scalars(
                select(ElectorRelationshipVerification).where(
                    ElectorRelationshipVerification.person_a_elector_id == primary.id,
                    ElectorRelationshipVerification.person_b_elector_id.in_(cand_ids),
                )
            )
        )
        verif_map = {v.person_b_elector_id: v for v in verifs}

    spouses: list[FamilyMapCandidateOut] = []
    children: list[FamilyMapCandidateOut] = []
    parents: list[FamilyMapCandidateOut] = []
    other_supported: list[FamilyMapCandidateOut] = []
    household_residents: list[FamilyMapCandidateOut] = []

    assigned_ids: set[UUID] = set()
    discovered_spouses: list[tuple[UUID, str, str]] = []
    dismissed_count = 0

    def _is_dismissed(eid: UUID) -> bool:
        v = verif_map.get(eid)
        return v is not None and v.verification_status == "dismissed"

    # Pass 1: Direct relationships anchored on primary voter
    seen_pool: set[UUID] = set()
    unique_pool: list[tuple[BoothElector, Booth]] = []
    for be, booth in pool:
        if be.id in seen_pool or be.id == primary.id:
            continue
        seen_pool.add(be.id)
        unique_pool.append((be, booth))

    for be, booth in unique_pool:
        c_name = normalize_elector_name(be.full_name)
        c_rel = normalize_elector_name(be.relative_name)
        c_rel_type = _normalize_rel_type(be.relative_type)
        c_gender = _normalize_gender(be.gender)
        c_house = normalize_house_number(be.house_no)
        c_section = _normalize_section(be.section_name)
        same_hs, same_hb = _household_flags(
            p_house=p_house,
            p_section=p_section,
            p_booth_id=primary.booth_id,
            c_house=c_house,
            c_section=c_section,
            c_booth_id=booth.id,
        )
        reasons: list[str] = []
        if same_hs:
            reasons.append("Same house number and section")
        elif same_hb:
            reasons.append("Same house number in same booth (section missing)")

        # A. Possible Spouse (candidate lists primary as Husband, OR primary lists candidate as Husband)
        m_c_rel_to_p = names_token_match(c_rel, p_name)
        m_p_rel_to_c = names_token_match(p_rel, c_name)

        if m_c_rel_to_p and c_rel_type == "husband":
            ev, expl = classify_relationship_evidence(
                name_match=m_c_rel_to_p,
                has_explicit_rel_type=True,
                same_house_and_section=same_hs,
                same_house_same_booth_no_section=same_hb,
            )
            r_list = ["Electoral roll lists primary voter as Husband", *reasons]
            if _is_dismissed(be.id) and not include_dismissed:
                dismissed_count += 1
                assigned_ids.add(be.id)
                continue
            item = _make_candidate_out(
                be=be,
                booth=booth,
                primary_booth_id=primary.booth_id,
                proposed=_spouse_label(c_gender),
                evidence_category=ev,
                evidence_explanation=expl,
                reasons=r_list,
                submitted_ids=submitted_ids,
                verif_map=verif_map,
            )
            spouses.append(item)
            assigned_ids.add(be.id)
            if ev == "STRONG_SOURCE_MATCH":
                discovered_spouses.append((be.id, item.full_name, c_name))
            continue

        if m_p_rel_to_c and p_rel_type == "husband":
            ev, expl = classify_relationship_evidence(
                name_match=m_p_rel_to_c,
                has_explicit_rel_type=True,
                same_house_and_section=same_hs,
                same_house_same_booth_no_section=same_hb,
            )
            r_list = ["Primary voter's electoral roll lists this person as Husband", *reasons]
            if _is_dismissed(be.id) and not include_dismissed:
                dismissed_count += 1
                assigned_ids.add(be.id)
                continue
            item = _make_candidate_out(
                be=be,
                booth=booth,
                primary_booth_id=primary.booth_id,
                proposed=_spouse_label(c_gender),
                evidence_category=ev,
                evidence_explanation=expl,
                reasons=r_list,
                submitted_ids=submitted_ids,
                verif_map=verif_map,
            )
            spouses.append(item)
            assigned_ids.add(be.id)
            if ev == "STRONG_SOURCE_MATCH":
                discovered_spouses.append((be.id, item.full_name, c_name))
            continue

        # B. Possible Children (candidate lists primary as Father or Mother)
        if m_c_rel_to_p and c_rel_type in ("father", "mother"):
            ev, expl = classify_relationship_evidence(
                name_match=m_c_rel_to_p,
                has_explicit_rel_type=True,
                same_house_and_section=same_hs,
                same_house_same_booth_no_section=same_hb,
            )
            r_list = [
                f"Electoral roll lists primary voter as {c_rel_type.title()}",
                *reasons,
            ]
            if _is_dismissed(be.id) and not include_dismissed:
                dismissed_count += 1
                assigned_ids.add(be.id)
                continue
            children.append(
                _make_candidate_out(
                    be=be,
                    booth=booth,
                    primary_booth_id=primary.booth_id,
                    proposed=_child_label(c_gender),
                    evidence_category=ev,
                    evidence_explanation=expl,
                    reasons=r_list,
                    submitted_ids=submitted_ids,
                    verif_map=verif_map,
                )
            )
            assigned_ids.add(be.id)
            continue

        # C. Possible Parents (primary lists candidate as Father or Mother)
        if m_p_rel_to_c and p_rel_type in ("father", "mother"):
            ev, expl = classify_relationship_evidence(
                name_match=m_p_rel_to_c,
                has_explicit_rel_type=True,
                same_house_and_section=same_hs,
                same_house_same_booth_no_section=same_hb,
            )
            parent_rel: ProposedRelationshipType = (
                "father"
                if p_rel_type == "father"
                else ("mother" if p_rel_type == "mother" else "possible_parent")
            )
            r_list = [
                f"Primary voter's electoral roll lists this person as {p_rel_type.title()}",
                *reasons,
            ]
            if _is_dismissed(be.id) and not include_dismissed:
                dismissed_count += 1
                assigned_ids.add(be.id)
                continue
            parents.append(
                _make_candidate_out(
                    be=be,
                    booth=booth,
                    primary_booth_id=primary.booth_id,
                    proposed=parent_rel,
                    evidence_category=ev,
                    evidence_explanation=expl,
                    reasons=r_list,
                    submitted_ids=submitted_ids,
                    verif_map=verif_map,
                )
            )
            assigned_ids.add(be.id)
            continue

        # D. Reciprocal relative-name match when relative_type is missing
        if (m_c_rel_to_p or m_p_rel_to_c) and (not c_rel_type or not p_rel_type):
            ev, expl = classify_relationship_evidence(
                name_match=m_c_rel_to_p or m_p_rel_to_c,
                has_explicit_rel_type=False,
                same_house_and_section=same_hs,
                same_house_same_booth_no_section=same_hb,
            )
            r_list = ["Relative-name match without explicit relationship type", *reasons]
            if _is_dismissed(be.id) and not include_dismissed:
                dismissed_count += 1
                assigned_ids.add(be.id)
                continue
            other_supported.append(
                _make_candidate_out(
                    be=be,
                    booth=booth,
                    primary_booth_id=primary.booth_id,
                    proposed="possible_relative",
                    evidence_category=ev,
                    evidence_explanation=expl,
                    reasons=r_list,
                    submitted_ids=submitted_ids,
                    verif_map=verif_map,
                )
            )
            assigned_ids.add(be.id)

    # Pass 2: Spouse-linked children, siblings (shared parent + household), parent's spouse, & household residents
    for be, booth in unique_pool:
        if be.id in assigned_ids:
            continue
        c_name = normalize_elector_name(be.full_name)
        c_rel = normalize_elector_name(be.relative_name)
        c_rel_type = _normalize_rel_type(be.relative_type)
        c_gender = _normalize_gender(be.gender)
        c_house = normalize_house_number(be.house_no)
        c_section = _normalize_section(be.section_name)
        same_hs, same_hb = _household_flags(
            p_house=p_house,
            p_section=p_section,
            p_booth_id=primary.booth_id,
            c_house=c_house,
            c_section=c_section,
            c_booth_id=booth.id,
        )
        reasons = []
        if same_hs:
            reasons.append("Same house number and section")
        elif same_hb:
            reasons.append("Same house number in same booth (section missing)")

        # Spouse-linked child (when candidate lists a strongly discovered spouse as Father/Mother)
        matched_spouse = None
        for sp_id, sp_disp, sp_norm in discovered_spouses:
            if c_rel_type in ("father", "mother") and names_token_match(c_rel, sp_norm):
                matched_spouse = (sp_id, sp_disp)
                break
        if matched_spouse is not None and (same_hs or same_hb):
            if _is_dismissed(be.id) and not include_dismissed:
                dismissed_count += 1
                assigned_ids.add(be.id)
                continue
            children.append(
                _make_candidate_out(
                    be=be,
                    booth=booth,
                    primary_booth_id=primary.booth_id,
                    proposed=_child_label(c_gender),
                    evidence_category="SUPPORTED_HOUSEHOLD_MATCH",
                    evidence_explanation=f"Electoral roll lists discovered spouse ({matched_spouse[1]}) as {c_rel_type.title()} with matching household/section.",
                    reasons=[
                        f"Linked via discovered spouse ({matched_spouse[1]})",
                        *reasons,
                    ],
                    submitted_ids=submitted_ids,
                    verif_map=verif_map,
                    via_elector_id=matched_spouse[0],
                    via_name=matched_spouse[1],
                )
            )
            assigned_ids.add(be.id)
            continue

        # Possible sibling: shares exact normalized parent name AND same house/section
        if (
            p_rel
            and p_rel_type in ("father", "mother")
            and c_rel_type == p_rel_type
            and names_token_match(c_rel, p_rel)
            and (same_hs or same_hb)
        ):
            if _is_dismissed(be.id) and not include_dismissed:
                dismissed_count += 1
                assigned_ids.add(be.id)
                continue
            other_supported.append(
                _make_candidate_out(
                    be=be,
                    booth=booth,
                    primary_booth_id=primary.booth_id,
                    proposed=_sibling_label(c_gender),
                    evidence_category="SUPPORTED_HOUSEHOLD_MATCH",
                    evidence_explanation=f"Shares same recorded {p_rel_type.title()} name and matching household/section.",
                    reasons=[
                        f"Shares recorded {p_rel_type.title()} name",
                        *reasons,
                    ],
                    submitted_ids=submitted_ids,
                    verif_map=verif_map,
                )
            )
            assigned_ids.add(be.id)
            continue

        # Possible mother (via primary's father) in same household
        if (
            p_rel
            and p_rel_type == "father"
            and c_rel_type == "husband"
            and names_token_match(c_rel, p_rel)
            and (same_hs or same_hb)
        ):
            if _is_dismissed(be.id) and not include_dismissed:
                dismissed_count += 1
                assigned_ids.add(be.id)
                continue
            parents.append(
                _make_candidate_out(
                    be=be,
                    booth=booth,
                    primary_booth_id=primary.booth_id,
                    proposed="mother",
                    evidence_category="SUPPORTED_HOUSEHOLD_MATCH",
                    evidence_explanation="Electoral roll lists primary voter's father as Husband with matching household/section.",
                    reasons=[
                        "Husband matches primary voter's recorded Father",
                        *reasons,
                    ],
                    submitted_ids=submitted_ids,
                    verif_map=verif_map,
                )
            )
            assigned_ids.add(be.id)
            continue

        # Separate unverified household residents (same house + section, no direct rel match)
        if same_hs or same_hb:
            if _is_dismissed(be.id) and not include_dismissed:
                dismissed_count += 1
                assigned_ids.add(be.id)
                continue
            ev, expl = classify_relationship_evidence(
                name_match=None,
                has_explicit_rel_type=bool(c_rel_type),
                same_house_and_section=same_hs,
                same_house_same_booth_no_section=same_hb,
            )
            household_residents.append(
                _make_candidate_out(
                    be=be,
                    booth=booth,
                    primary_booth_id=primary.booth_id,
                    proposed="household_member",
                    evidence_category=ev,
                    evidence_explanation=expl,
                    reasons=reasons,
                    submitted_ids=submitted_ids,
                    verif_map=verif_map,
                )
            )
            assigned_ids.add(be.id)

    spouses_s = _sort_candidates(spouses)[:safe_limit]
    children_s = _sort_candidates(children)[:safe_limit]
    parents_s = _sort_candidates(parents)[:safe_limit]
    other_s = _sort_candidates(other_supported)[:safe_limit]
    residents_s = _sort_candidates(household_residents)[:safe_limit]

    all_items = [*spouses_s, *children_s, *parents_s, *other_s, *residents_s]
    cross_booth_count = sum(1 for item in all_items if item.is_different_booth)

    return FamilyMapOut(
        primary=FamilyMapPrimaryOut(
            elector_id=primary.id,
            full_name=format_voter_name(primary.full_name) or primary.full_name,
            relative_name=format_voter_name(primary.relative_name)
            if primary.relative_name
            else None,
            relative_type=primary.relative_type,
            gender=primary.gender,
            age=primary.age,
            serial_number=primary.serial_number,
            booth_id=primary_booth.id,
            booth_code=primary_booth.code,
            booth_short=format_short_booth_address(
                booth_code=primary_booth.code, booth_name=primary_booth.display_name
            ),
            house_no=primary.house_no,
            section_name=primary.section_name,
            short_address=format_short_elector_address(
                house_no=primary.house_no,
                section_name=primary.section_name,
                full_address=primary.address,
            ),
        ),
        possible_spouses=spouses_s,
        possible_children=children_s,
        possible_parents=parents_s,
        other_supported_relationships=other_s,
        household_residents=residents_s,
        dismissed_count=dismissed_count,
        total_candidates=len(all_items),
        cross_booth_count=cross_booth_count,
        authorized_booth_count=len(authorized_booths),
    )


def verify_family_relationship(
    db: Session,
    *,
    actor_user_id: UUID,
    authorized_booths: set[UUID],
    person_a_elector_id: UUID,
    person_b_elector_id: UUID,
    action: str,
    proposed_relationship: str,
    confirmed_relationship: str | None = None,
    evidence_category: str = "POSSIBLE_MATCH",
    evidence_source: str = "electoral_roll",
    audit_notes: str | None = None,
    request_id: str | None = None,
) -> RelationshipVerificationOut:
    if person_a_elector_id == person_b_elector_id:
        raise AppError(400, "SELF_RELATIONSHIP", "A voter cannot be linked to themselves.")

    person_a = db.get(BoothElector, person_a_elector_id)
    person_b = db.get(BoothElector, person_b_elector_id)
    if person_a is None or person_b is None:
        raise AppError(404, "ELECTOR_NOT_FOUND", "Elector record not found.")
    if person_a.booth_id not in authorized_booths or person_b.booth_id not in authorized_booths:
        raise AppError(
            403, "FORBIDDEN", "Both voters must belong to your authorised geographic scope."
        )

    if action == "correct" and not confirmed_relationship:
        raise AppError(
            400,
            "CONFIRMED_RELATIONSHIP_REQUIRED",
            "Select the corrected relationship type before saving.",
        )

    status_map = {"confirm": "confirmed", "correct": "corrected", "dismiss": "dismissed"}
    if action not in status_map:
        raise AppError(400, "INVALID_ACTION", "Unsupported verification action.")
    new_status = status_map[action]
    now = utc_now()

    existing = db.scalar(
        select(ElectorRelationshipVerification).where(
            ElectorRelationshipVerification.person_a_elector_id == person_a_elector_id,
            ElectorRelationshipVerification.person_b_elector_id == person_b_elector_id,
        )
    )
    final_rel = confirmed_relationship if action != "dismiss" else None
    if existing is None:
        rec = ElectorRelationshipVerification(
            person_a_elector_id=person_a_elector_id,
            person_b_elector_id=person_b_elector_id,
            proposed_relationship=proposed_relationship,
            confirmed_relationship=final_rel,
            verification_status=new_status,
            evidence_category=evidence_category,
            evidence_source=evidence_source,
            verification_method="surveyor_manual",
            verified_by_user_id=actor_user_id,
            verified_at=now,
            revoked_at=None,
            revoked_by_user_id=None,
            audit_notes=audit_notes,
        )
        db.add(rec)
    else:
        existing.proposed_relationship = proposed_relationship
        existing.confirmed_relationship = final_rel
        existing.verification_status = new_status
        existing.evidence_category = evidence_category
        existing.evidence_source = evidence_source
        existing.verified_by_user_id = actor_user_id
        existing.verified_at = now
        existing.revoked_at = None
        existing.revoked_by_user_id = None
        existing.audit_notes = audit_notes
        rec = existing

    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action=f"relationship.{new_status}",
        target_type="elector_relationship_verification",
        target_id=rec.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(rec)
    return RelationshipVerificationOut(
        id=rec.id,
        person_a_elector_id=rec.person_a_elector_id,
        person_b_elector_id=rec.person_b_elector_id,
        proposed_relationship=rec.proposed_relationship,
        confirmed_relationship=rec.confirmed_relationship,
        verification_status=rec.verification_status,  # type: ignore[arg-type]
        evidence_category=rec.evidence_category,  # type: ignore[arg-type]
        evidence_source=rec.evidence_source,
        verification_method=rec.verification_method,
        verified_by_user_id=rec.verified_by_user_id,
        verified_at=rec.verified_at,
        revoked_at=rec.revoked_at,
        audit_notes=rec.audit_notes,
    )


def revoke_family_relationship(
    db: Session,
    *,
    actor_user_id: UUID,
    authorized_booths: set[UUID],
    verification_id: UUID,
    audit_notes: str | None = None,
    request_id: str | None = None,
) -> RelationshipVerificationOut:
    rec = db.get(ElectorRelationshipVerification, verification_id)
    if rec is None:
        raise AppError(404, "VERIFICATION_NOT_FOUND", "Relationship verification not found.")
    person_a = db.get(BoothElector, rec.person_a_elector_id)
    person_b = db.get(BoothElector, rec.person_b_elector_id)
    if (
        person_a is None
        or person_b is None
        or person_a.booth_id not in authorized_booths
        or person_b.booth_id not in authorized_booths
    ):
        raise AppError(403, "FORBIDDEN", "Relationship is outside your authorised scope.")

    now = utc_now()
    rec.verification_status = "revoked"
    rec.revoked_at = now
    rec.revoked_by_user_id = actor_user_id
    if audit_notes:
        rec.audit_notes = audit_notes
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="relationship.revoked",
        target_type="elector_relationship_verification",
        target_id=rec.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(rec)
    return RelationshipVerificationOut(
        id=rec.id,
        person_a_elector_id=rec.person_a_elector_id,
        person_b_elector_id=rec.person_b_elector_id,
        proposed_relationship=rec.proposed_relationship,
        confirmed_relationship=rec.confirmed_relationship,
        verification_status=rec.verification_status,  # type: ignore[arg-type]
        evidence_category=rec.evidence_category,  # type: ignore[arg-type]
        evidence_source=rec.evidence_source,
        verification_method=rec.verification_method,
        verified_by_user_id=rec.verified_by_user_id,
        verified_at=rec.verified_at,
        revoked_at=rec.revoked_at,
        audit_notes=rec.audit_notes,
    )
