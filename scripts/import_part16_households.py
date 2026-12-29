"""Idempotent import of Mandrem Part 16 (AC01-016) household groupings into Supabase.

Reads D:\\mapU\\Mandrem_Part16_Family_Wise_Voters_Detailed.xlsx:
1. Validates all 901 voter records against existing AC01-016 booth_electors rows
   (preserving serial numbers and leading-zero house numbers like '02', '03', '3').
2. Creates/reuses HouseholdReference rows (AC01-016-H001 .. AC01-016-H378) from
   the Household Summary sheet.
3. Creates/updates verified family links in elector_relationship_verifications
   ONLY where explicit electoral-roll relationship evidence (Father/Husband/Mother)
   exists within the same exact house number (never merging by surname alone).

Running without --apply performs a read-only dry run.
"""

from __future__ import annotations

import argparse
import sys
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from openpyxl import load_workbook
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "apps" / "api" / "src"))

from mapu_api.modules.assignments.models import BoothElector, HouseholdReference
from mapu_api.modules.organisation.models import Booth, User
from mapu_api.modules.surveys.models import ElectorRelationshipVerification

DEFAULT_XLSX = REPO_ROOT / "Mandrem_Part16_Family_Wise_Voters_Detailed.xlsx"
BOOTH_CODE = "AC01-016"


def _norm_name(val: str | None) -> str:
    if not val:
        return ""
    s = unicodedata.normalize("NFKC", str(val)).casefold().replace("'", "").replace("\u2019", "")
    return " ".join("".join(ch if ch.isalnum() else " " for ch in s).split())


def _load_db_url() -> str:
    import os

    url = os.environ.get("MAPU_DATABASE_URL") or os.environ.get("MAPU_SUPABASE_DATABASE_URL")
    if not url:
        env_file = REPO_ROOT / ".env.deploy"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                if line.startswith("MAPU_SUPABASE_DATABASE_URL="):
                    url = line.split("=", 1)[1].strip().strip("\"'")
                    break
    if not url:
        raise RuntimeError("Set MAPU_DATABASE_URL or MAPU_SUPABASE_DATABASE_URL in .env.deploy")
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def run_import(*, xlsx_path: Path, apply: bool) -> int:
    wb = load_workbook(xlsx_path, read_only=True, data_only=True)
    ws_v = wb["Family-wise Voters"]
    v_rows = [r for r in list(ws_v.iter_rows(values_only=True))[3:] if r[4] is not None]
    ws_h = wb["Household Summary"]
    h_rows = [r for r in list(ws_h.iter_rows(values_only=True))[3:] if r[0] is not None]

    engine = create_engine(_load_db_url(), pool_pre_ping=True)
    with Session(engine) as db:
        if not apply:
            db.execute(text("SET TRANSACTION READ ONLY"))

        booth = db.scalar(select(Booth).where(Booth.code == BOOTH_CODE))
        if booth is None:
            raise RuntimeError(f"Booth {BOOTH_CODE} not found in database.")

        admin_user = db.scalar(select(User).where(User.email == "admin@mapu.pro")) or db.scalar(
            select(User).limit(1)
        )
        if admin_user is None:
            raise RuntimeError("No user found in users table for created_by/verified_by.")

        db_electors = list(
            db.scalars(
                select(BoothElector)
                .where(BoothElector.booth_id == booth.id)
                .order_by(BoothElector.serial_number.asc())
            )
        )
        by_key: dict[tuple[str, str, int], list[BoothElector]] = {}
        for be in db_electors:
            k = (
                (be.full_name or "").strip().lower(),
                (be.house_no or "").strip(),
                int(be.age or 0),
            )
            by_key.setdefault(k, []).append(be)

        matched: list[BoothElector] = []
        unmatched = 0
        ambiguous = 0
        for r in v_rows:
            hno = str(r[1]).strip() if r[1] is not None else ""
            vname = str(r[4]).strip()
            age = int(r[8]) if r[8] is not None else 0
            hits = by_key.get((vname.lower(), hno, age), [])
            if len(hits) == 1:
                matched.append(hits[0])
            elif len(hits) > 1:
                ambiguous += 1
            else:
                unmatched += 1

        # 1. HouseholdReference records (AC01-016-H001 .. AC01-016-H378)
        existing_refs = {
            r.reference_code: r
            for r in db.scalars(
                select(HouseholdReference).where(HouseholdReference.booth_id == booth.id)
            )
        }
        hh_inserted = 0
        hh_unchanged = 0
        for r in h_rows:
            hh_id = str(r[0]).strip()
            ref_code = f"{BOOTH_CODE}-{hh_id}"
            if ref_code in existing_refs:
                hh_unchanged += 1
                continue
            hh_inserted += 1
            if apply:
                db.add(
                    HouseholdReference(
                        id=uuid4(),
                        booth_id=booth.id,
                        reference_code=ref_code,
                        status="available",
                        is_synthetic=False,
                        created_by=admin_user.id,
                    )
                )

        # 2. Evidence-based relationship links within the same exact house_no
        by_exact_house: dict[str, list[BoothElector]] = {}
        for be in db_electors:
            h = (be.house_no or "").strip()
            if h:
                by_exact_house.setdefault(h, []).append(be)

        existing_pairs = set(
            db.execute(
                select(
                    ElectorRelationshipVerification.person_a_elector_id,
                    ElectorRelationshipVerification.person_b_elector_id,
                )
            ).all()
        )
        rel_inserted = 0
        rel_skipped = 0
        now = datetime.now(UTC)

        for members in by_exact_house.values():
            if len(members) < 2:
                continue
            by_norm_name = {_norm_name(m.full_name): m for m in members}
            for child in members:
                rname = _norm_name(child.relative_name)
                rtype = (child.relative_type or "").strip().lower()
                if not rname or rtype not in ("father", "husband", "mother"):
                    continue
                parent = by_norm_name.get(rname)
                if parent is None or parent.id == child.id:
                    continue
                pair = (parent.id, child.id)
                if pair in existing_pairs:
                    rel_skipped += 1
                    continue
                existing_pairs.add(pair)
                g = (child.gender or "").strip().lower()
                if rtype == "husband":
                    rel = "wife" if g == "female" else "other_relative"
                elif rtype in ("father", "mother"):
                    rel = (
                        "son"
                        if g == "male"
                        else ("daughter" if g == "female" else "other_relative")
                    )
                else:
                    rel = "other_relative"
                rel_inserted += 1
                if apply:
                    db.add(
                        ElectorRelationshipVerification(
                            id=uuid4(),
                            person_a_elector_id=parent.id,
                            person_b_elector_id=child.id,
                            proposed_relationship=rel,
                            confirmed_relationship=rel,
                            verification_status="confirmed",
                            evidence_category="STRONG_SOURCE_MATCH",
                            evidence_source="part16_workbook_roll",
                            verification_method="electoral_roll_import",
                            verified_by_user_id=admin_user.id,
                            verified_at=now,
                        )
                    )

        if apply:
            db.commit()

        print(
            f"PART16_IMPORT ({'APPLY' if apply else 'DRY_RUN'}): "
            f"workbook_voters={len(v_rows)} matched={len(matched)} "
            f"unmatched={unmatched} ambiguous={ambiguous} | "
            f"households_total={len(h_rows)} hh_inserted={hh_inserted} hh_unchanged={hh_unchanged} | "
            f"rel_inserted={rel_inserted} rel_existing={rel_skipped}"
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--xlsx", type=Path, default=DEFAULT_XLSX)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    return run_import(xlsx_path=args.xlsx, apply=args.apply)


if __name__ == "__main__":
    raise SystemExit(main())
