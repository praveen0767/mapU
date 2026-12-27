"""Evidence-based Multi-Generation Family Relationship Mapping Engine.

Discovers possible spouse, parents, children, siblings, grandchildren, grandparents,
and household residents from authorized BoothElector master records using bounded
breadth-first traversal without mutating voter data or assuming unverified matches
are confirmed relationships or survey consent.
"""

from __future__ import annotations

import re
import unicodedata
from collections import deque
from dataclasses import dataclass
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
    FamilyTreeEdgeOut,
    FamilyTreeNodeOut,
    FamilyTreeOut,
    ProposedRelationshipType,
    RelationshipVerificationOut,
    RelationshipVerificationStatus,
    TreeNodeType,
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


def _fetch_frontier_candidates(
    db: Session,
    *,
    authorized_booths: set[UUID],
    exclude_ids: set[UUID],
    name_tokens: set[str],
    house_nos: set[str],
    max_rows: int = 1200,
    chunk_size: int = 400,
) -> list[tuple[BoothElector, Booth]]:
    """Fetch bounded candidate pool in chunks without loading the full electoral roll."""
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

    results: list[tuple[BoothElector, Booth]] = []
    offset = 0
    while offset < max_rows:
        batch_limit = min(chunk_size, max_rows - offset)
        stmt = (
            select(BoothElector, Booth)
            .join(Booth, Booth.id == BoothElector.booth_id)
            .where(
                BoothElector.booth_id.in_(authorized_booths),
                or_(*conds),
            )
            .order_by(Booth.code.asc(), BoothElector.serial_number.asc())
            .offset(offset)
            .limit(batch_limit)
        )
        if exclude_ids and len(exclude_ids) <= 200:
            stmt = stmt.where(~BoothElector.id.in_(exclude_ids))
        batch = list(db.execute(stmt).all())
        if not batch:
            break
        for be, booth in batch:
            if be.id not in exclude_ids:
                results.append((be, booth))
        if len(batch) < batch_limit:
            break
        offset += len(batch)
    return results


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


@dataclass
class _DiscoveredNode:
    be: BoothElector
    booth: Booth
    node_type: TreeNodeType
    proposed: ProposedRelationshipType
    evidence_category: EvidenceCategory
    evidence_explanation: str
    reasons: list[str]
    depth: int
    path: list[UUID]
    via_elector_id: UUID | None = None
    via_name: str | None = None
    bucket: str = "other"  # spouse | child | parent | other | resident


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
    limit_per_group: int | None = None,
    include_dismissed: bool = False,
    max_depth: int = 3,
    max_nodes: int = 200,
) -> FamilyMapOut:
    primary = db.get(BoothElector, primary_elector_id)
    if primary is None:
        raise AppError(404, "ELECTOR_NOT_FOUND", "Primary voter not found.")
    if primary.booth_id not in authorized_booths:
        raise AppError(403, "FORBIDDEN", "Voter booth is outside your authorised geographic scope.")
    primary_booth = db.get(Booth, primary.booth_id)
    if primary_booth is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Primary voter booth not found.")

    safe_depth = max(1, min(max_depth, 4))
    safe_max_nodes = max(20, min(max_nodes, 500))

    discovered: dict[UUID, _DiscoveredNode] = {}
    edges_raw: list[
        tuple[UUID, UUID, ProposedRelationshipType, EvidenceCategory, str, bool, int]
    ] = []
    edge_keys: set[tuple[UUID, UUID, str]] = set()
    has_more = False

    def _add_edge(
        src: UUID,
        dst: UUID,
        rel: ProposedRelationshipType,
        ev: EvidenceCategory,
        expl: str,
        is_direct: bool,
        depth: int,
    ) -> None:
        key = (src, dst, rel)
        if key in edge_keys:
            return
        edge_keys.add(key)
        edges_raw.append((src, dst, rel, ev, expl, is_direct, depth))

    # Queue holds (anchor_be, anchor_booth, depth, path_from_root, anchor_node_type)
    queue: deque[tuple[BoothElector, Booth, int, list[UUID], TreeNodeType]] = deque()
    queue.append((primary, primary_booth, 0, [primary.id], "root"))
    seen_anchors: set[UUID] = {primary.id}

    while queue:
        anchor_be, anchor_booth, depth, path, anchor_type = queue.popleft()
        if depth >= safe_depth:
            continue
        if len(discovered) >= safe_max_nodes:
            has_more = True
            break

        a_name = normalize_elector_name(anchor_be.full_name)
        a_rel = normalize_elector_name(anchor_be.relative_name)
        a_rel_type = _normalize_rel_type(anchor_be.relative_type)
        a_house = normalize_house_number(anchor_be.house_no)
        a_section = _normalize_section(anchor_be.section_name)

        tokens: set[str] = set()
        if a_name:
            tokens.add(a_name.split()[0])
        if a_rel:
            tokens.add(a_rel.split()[0])
        houses: set[str] = {a_house} if (depth == 0 and a_house) else set()

        pool = _fetch_frontier_candidates(
            db,
            authorized_booths=authorized_booths,
            exclude_ids={primary.id, anchor_be.id},
            name_tokens=tokens,
            house_nos=houses,
            max_rows=1200,
        )

        # Deduplicate pool for this hop
        seen_hop: set[UUID] = set()
        hop_pool: list[tuple[BoothElector, Booth]] = []
        for be, booth in pool:
            if be.id in seen_hop or be.id == primary.id or be.id == anchor_be.id:
                continue
            seen_hop.add(be.id)
            hop_pool.append((be, booth))

        next_depth = depth + 1
        anchor_display = format_voter_name(anchor_be.full_name) or anchor_be.full_name

        for be, booth in hop_pool:
            c_name = normalize_elector_name(be.full_name)
            c_rel = normalize_elector_name(be.relative_name)
            c_rel_type = _normalize_rel_type(be.relative_type)
            c_gender = _normalize_gender(be.gender)
            c_house = normalize_house_number(be.house_no)
            c_section = _normalize_section(be.section_name)
            same_hs, same_hb = _household_flags(
                p_house=a_house,
                p_section=a_section,
                p_booth_id=anchor_booth.id,
                c_house=c_house,
                c_section=c_section,
                c_booth_id=booth.id,
            )
            reasons: list[str] = []
            if same_hs:
                reasons.append("Same house number and section")
            elif same_hb:
                reasons.append("Same house number in same booth (section missing)")

            m_c_rel_to_a = names_token_match(c_rel, a_name)
            m_a_rel_to_c = names_token_match(a_rel, c_name)

            matched_rel: ProposedRelationshipType | None = None
            matched_ev: EvidenceCategory | None = None
            matched_expl: str = ""
            matched_node_type: TreeNodeType = "extended"
            matched_bucket = "other"

            # 1. Spouse (candidate lists anchor as Husband, OR anchor lists candidate as Husband)
            if m_c_rel_to_a and c_rel_type == "husband":
                matched_ev, matched_expl = classify_relationship_evidence(
                    name_match=m_c_rel_to_a,
                    has_explicit_rel_type=True,
                    same_house_and_section=same_hs,
                    same_house_same_booth_no_section=same_hb,
                )
                matched_rel = _spouse_label(c_gender)
                reasons.insert(0, f"Electoral roll lists {anchor_display} as Husband")
                matched_node_type = "spouse" if depth == 0 else "extended"
                matched_bucket = "spouse" if depth == 0 else "other"
            elif m_a_rel_to_c and a_rel_type == "husband":
                matched_ev, matched_expl = classify_relationship_evidence(
                    name_match=m_a_rel_to_c,
                    has_explicit_rel_type=True,
                    same_house_and_section=same_hs,
                    same_house_same_booth_no_section=same_hb,
                )
                matched_rel = _spouse_label(c_gender)
                reasons.insert(0, f"{anchor_display}'s electoral roll lists this person as Husband")
                matched_node_type = "spouse" if depth == 0 else "extended"
                matched_bucket = "spouse" if depth == 0 else "other"

            # 2. Child (candidate lists anchor as Father or Mother)
            elif m_c_rel_to_a and c_rel_type in ("father", "mother"):
                matched_ev, matched_expl = classify_relationship_evidence(
                    name_match=m_c_rel_to_a,
                    has_explicit_rel_type=True,
                    same_house_and_section=same_hs,
                    same_house_same_booth_no_section=same_hb,
                )
                matched_rel = _child_label(c_gender)
                reasons.insert(0, f"Electoral roll lists {anchor_display} as {c_rel_type.title()}")
                if depth == 0:
                    matched_node_type = "child"
                    matched_bucket = "child"
                elif anchor_type == "spouse":
                    # Spouse-linked child goes into possible_children when household matches
                    matched_node_type = "child"
                    matched_bucket = "child" if (same_hs or same_hb) else "other"
                else:
                    matched_node_type = "extended"
                    matched_bucket = "other"

            # 3. Parent (anchor lists candidate as Father or Mother)
            elif m_a_rel_to_c and a_rel_type in ("father", "mother"):
                matched_ev, matched_expl = classify_relationship_evidence(
                    name_match=m_a_rel_to_c,
                    has_explicit_rel_type=True,
                    same_house_and_section=same_hs,
                    same_house_same_booth_no_section=same_hb,
                )
                matched_rel = (
                    "father"
                    if a_rel_type == "father"
                    else ("mother" if a_rel_type == "mother" else "possible_parent")
                )
                reasons.insert(
                    0,
                    f"{anchor_display}'s electoral roll lists this person as {a_rel_type.title()}",
                )
                matched_node_type = "parent" if depth == 0 else "extended"
                matched_bucket = "parent" if depth == 0 else "other"

            # 4. Reciprocal relative-name match when relative_type is missing
            elif (m_c_rel_to_a or m_a_rel_to_c) and (not c_rel_type or not a_rel_type):
                matched_ev, matched_expl = classify_relationship_evidence(
                    name_match=m_c_rel_to_a or m_a_rel_to_c,
                    has_explicit_rel_type=False,
                    same_house_and_section=same_hs,
                    same_house_same_booth_no_section=same_hb,
                )
                matched_rel = "possible_relative"
                reasons.insert(0, "Relative-name match without explicit relationship type")
                matched_node_type = "extended"
                matched_bucket = "other"

            # 5. Depth 0 only: Siblings (shared parent + household), Parent's spouse (Mother), & Unverified residents
            elif depth == 0:
                if (
                    a_rel
                    and a_rel_type in ("father", "mother")
                    and c_rel_type == a_rel_type
                    and names_token_match(c_rel, a_rel)
                    and (same_hs or same_hb)
                ):
                    matched_ev = "SUPPORTED_HOUSEHOLD_MATCH"
                    matched_expl = f"Shares same recorded {a_rel_type.title()} name and matching household/section."
                    matched_rel = _sibling_label(c_gender)
                    reasons.insert(0, f"Shares recorded {a_rel_type.title()} name")
                    matched_node_type = "sibling"
                    matched_bucket = "other"
                elif (
                    a_rel
                    and a_rel_type == "father"
                    and c_rel_type == "husband"
                    and names_token_match(c_rel, a_rel)
                    and (same_hs or same_hb)
                ):
                    matched_ev = "SUPPORTED_HOUSEHOLD_MATCH"
                    matched_expl = "Electoral roll lists primary voter's father as Husband with matching household/section."
                    matched_rel = "mother"
                    reasons.insert(0, "Husband matches primary voter's recorded Father")
                    matched_node_type = "parent"
                    matched_bucket = "parent"
                elif same_hs or same_hb:
                    matched_ev, matched_expl = classify_relationship_evidence(
                        name_match=None,
                        has_explicit_rel_type=bool(c_rel_type),
                        same_house_and_section=same_hs,
                        same_house_same_booth_no_section=same_hb,
                    )
                    matched_rel = "household_member"
                    matched_node_type = "household_resident"
                    matched_bucket = "resident"

            if matched_rel is None or matched_ev is None:
                continue

            _add_edge(
                anchor_be.id,
                be.id,
                matched_rel,
                matched_ev,
                matched_expl,
                depth == 0 and matched_bucket != "resident",
                next_depth,
            )

            existing_node = discovered.get(be.id)
            should_promote = (
                existing_node is not None
                and existing_node.bucket == "resident"
                and matched_bucket != "resident"
            ) or (
                existing_node is not None
                and _EVIDENCE_RANK[matched_ev] < _EVIDENCE_RANK[existing_node.evidence_category]
                and matched_bucket != "resident"
            )

            if existing_node is None or should_promote:
                if existing_node is None and len(discovered) >= safe_max_nodes:
                    has_more = True
                    continue
                new_path = [*path, be.id]
                discovered[be.id] = _DiscoveredNode(
                    be=be,
                    booth=booth,
                    node_type=matched_node_type,
                    proposed=matched_rel,
                    evidence_category=matched_ev,
                    evidence_explanation=matched_expl,
                    reasons=reasons,
                    depth=next_depth,
                    path=new_path,
                    via_elector_id=anchor_be.id if depth > 0 else None,
                    via_name=anchor_display if depth > 0 else None,
                    bucket=matched_bucket,
                )
                # Only expand STRONG_SOURCE_MATCH or SUPPORTED_HOUSEHOLD_MATCH non-resident nodes
                if (
                    be.id not in seen_anchors
                    and matched_bucket != "resident"
                    and matched_ev in ("STRONG_SOURCE_MATCH", "SUPPORTED_HOUSEHOLD_MATCH")
                ):
                    seen_anchors.add(be.id)
                    queue.append((be, booth, next_depth, new_path, matched_node_type))

    # Batch-load submitted statuses & verification statuses
    cand_ids = list(discovered.keys())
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

    dismissed_count = 0
    active_nodes: dict[UUID, _DiscoveredNode] = {}
    for eid, node in discovered.items():
        v = verif_map.get(eid)
        if v is not None and v.verification_status == "dismissed" and not include_dismissed:
            dismissed_count += 1
            continue
        active_nodes[eid] = node

    spouses: list[FamilyMapCandidateOut] = []
    children: list[FamilyMapCandidateOut] = []
    parents: list[FamilyMapCandidateOut] = []
    other_supported: list[FamilyMapCandidateOut] = []
    household_residents: list[FamilyMapCandidateOut] = []
    tree_nodes: list[FamilyTreeNodeOut] = []

    primary_full_name = format_voter_name(primary.full_name) or primary.full_name
    primary_rel_name = format_voter_name(primary.relative_name) if primary.relative_name else None
    primary_booth_short = format_short_booth_address(
        booth_code=primary_booth.code, booth_name=primary_booth.display_name
    )
    primary_short_addr = format_short_elector_address(
        house_no=primary.house_no,
        section_name=primary.section_name,
        full_address=primary.address,
    )

    tree_nodes.append(
        FamilyTreeNodeOut(
            elector_id=primary.id,
            full_name=primary_full_name,
            relative_name=primary_rel_name,
            relative_type=primary.relative_type,
            gender=primary.gender,
            age=primary.age,
            booth_id=primary_booth.id,
            booth_code=primary_booth.code,
            booth_short=primary_booth_short,
            serial_number=primary.serial_number,
            house_no=primary.house_no,
            section_name=primary.section_name,
            short_address=primary_short_addr,
            node_type="root",
            proposed_relationship="self",
            relationship_label="Primary Voter",
            evidence_category="STRONG_SOURCE_MATCH",
            evidence_explanation="Selected household anchor.",
            verification_status="unverified",
            depth=0,
            discovery_path=[primary.id],
        )
    )

    for eid, node in active_nodes.items():
        be, booth = node.be, node.booth
        verif = verif_map.get(eid)
        v_status: RelationshipVerificationStatus = "unverified"
        confirmed_rel: ConfirmedRelationshipType | None = None
        verified_at = None
        verif_id = None
        if verif is not None:
            verif_id = verif.id
            v_status = verif.verification_status  # type: ignore[assignment]
            confirmed_rel = verif.confirmed_relationship  # type: ignore[assignment]
            verified_at = verif.verified_at

        full_name = format_voter_name(be.full_name) or be.full_name
        rel_name = format_voter_name(be.relative_name) if be.relative_name else None
        booth_short = format_short_booth_address(
            booth_code=booth.code, booth_name=booth.display_name
        )
        short_addr = format_short_elector_address(
            house_no=be.house_no, section_name=be.section_name, full_address=be.address
        )
        rel_label = _REL_LABELS.get(node.proposed, node.proposed.replace("_", " ").title())
        is_sub = eid in submitted_ids
        is_diff = booth.id != primary.booth_id

        cand_out = FamilyMapCandidateOut(
            elector_id=eid,
            full_name=full_name,
            relative_name=rel_name,
            relative_type=be.relative_type,
            gender=be.gender,
            age=be.age,
            serial_number=be.serial_number,
            booth_id=booth.id,
            booth_code=booth.code,
            booth_short=booth_short,
            house_no=be.house_no,
            section_name=be.section_name,
            short_address=short_addr,
            proposed_relationship=node.proposed,
            relationship_label=rel_label,
            evidence_category=node.evidence_category,
            evidence_explanation=node.evidence_explanation,
            match_reasons=node.reasons,
            via_elector_id=node.via_elector_id,
            via_name=node.via_name,
            already_submitted=is_sub,
            is_different_booth=is_diff,
            verification_id=verif_id,
            verification_status=v_status,
            confirmed_relationship=confirmed_rel,
            verified_at=verified_at,
        )
        if node.bucket == "spouse":
            spouses.append(cand_out)
        elif node.bucket == "child":
            children.append(cand_out)
        elif node.bucket == "parent":
            parents.append(cand_out)
        elif node.bucket == "resident":
            household_residents.append(cand_out)
        else:
            other_supported.append(cand_out)

        tree_nodes.append(
            FamilyTreeNodeOut(
                elector_id=eid,
                full_name=full_name,
                relative_name=rel_name,
                relative_type=be.relative_type,
                gender=be.gender,
                age=be.age,
                booth_id=booth.id,
                booth_code=booth.code,
                booth_short=booth_short,
                serial_number=be.serial_number,
                house_no=be.house_no,
                section_name=be.section_name,
                short_address=short_addr,
                node_type=node.node_type,
                proposed_relationship=node.proposed,
                relationship_label=rel_label,
                evidence_category=node.evidence_category,
                evidence_explanation=node.evidence_explanation,
                verification_status=v_status,
                confirmed_relationship=confirmed_rel,
                verification_id=verif_id,
                already_submitted=is_sub,
                is_different_booth=is_diff,
                depth=node.depth,
                discovery_path=node.path,
            )
        )

    spouses_s = _sort_candidates(spouses)
    children_s = _sort_candidates(children)
    parents_s = _sort_candidates(parents)
    other_s = _sort_candidates(other_supported)
    residents_s = _sort_candidates(household_residents)
    if limit_per_group is not None:
        spouses_s = spouses_s[:limit_per_group]
        children_s = children_s[:limit_per_group]
        parents_s = parents_s[:limit_per_group]
        other_s = other_s[:limit_per_group]
        residents_s = residents_s[:limit_per_group]

    visible_ids = {primary.id} | set(active_nodes.keys())
    tree_edges: list[FamilyTreeEdgeOut] = []
    for src, dst, rel, ev, expl, is_direct, edepth in edges_raw:
        if src not in visible_ids or dst not in visible_ids:
            continue
        verif = verif_map.get(dst)
        tree_edges.append(
            FamilyTreeEdgeOut(
                source_elector_id=src,
                target_elector_id=dst,
                proposed_relationship=rel,
                relationship_label=_REL_LABELS.get(rel, rel.replace("_", " ").title()),
                evidence_category=ev,
                evidence_explanation=expl,
                is_direct_relationship=is_direct,
                discovery_depth=edepth,
                verification_status=(
                    verif.verification_status if verif else "unverified"  # type: ignore[arg-type]
                ),
            )
        )

    all_items = [*spouses_s, *children_s, *parents_s, *other_s, *residents_s]
    cross_booth_count = sum(1 for item in all_items if item.is_different_booth)
    direct_count = sum(1 for n in active_nodes.values() if n.depth == 1 and n.bucket != "resident")
    indirect_count = sum(1 for n in active_nodes.values() if n.depth > 1 and n.bucket != "resident")
    resident_count = sum(1 for n in active_nodes.values() if n.bucket == "resident")

    tree_nodes_sorted = sorted(
        tree_nodes,
        key=lambda n: (n.depth, 1 if n.is_different_booth else 0, n.booth_code, n.serial_number),
    )

    tree = FamilyTreeOut(
        root_elector_id=primary.id,
        nodes=tree_nodes_sorted,
        edges=tree_edges,
        total_nodes=len(tree_nodes_sorted),
        total_edges=len(tree_edges),
        direct_relationship_count=direct_count,
        indirect_relationship_count=indirect_count,
        household_resident_count=resident_count,
        cross_booth_count=cross_booth_count,
        authorized_booth_count=len(authorized_booths),
        discovery_depth=safe_depth,
        has_more=has_more,
    )

    return FamilyMapOut(
        primary=FamilyMapPrimaryOut(
            elector_id=primary.id,
            full_name=primary_full_name,
            relative_name=primary_rel_name,
            relative_type=primary.relative_type,
            gender=primary.gender,
            age=primary.age,
            serial_number=primary.serial_number,
            booth_id=primary_booth.id,
            booth_code=primary_booth.code,
            booth_short=primary_booth_short,
            house_no=primary.house_no,
            section_name=primary.section_name,
            short_address=primary_short_addr,
        ),
        possible_spouses=spouses_s,
        possible_children=children_s,
        possible_parents=parents_s,
        other_supported_relationships=other_s,
        household_residents=residents_s,
        tree=tree,
        dismissed_count=dismissed_count,
        total_candidates=len(all_items),
        cross_booth_count=cross_booth_count,
        authorized_booth_count=len(authorized_booths),
        has_more=has_more,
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
