"""Extract all Mandrem AC-01 (Parts 1-48) electors from the official Electoral Roll 2027 PDF
and upsert them idempotently into PostgreSQL `public.booth_electors`.

Usage:
    uv run --project apps/api python scripts/import_mandrem_electoral_roll.py
"""

from __future__ import annotations

import hashlib
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from pypdf import PdfReader
from sqlalchemy import create_engine, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

# Allow importing mapu_api models
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "apps" / "api" / "src"))

from mapu_api.modules.assignments.models import BoothElector  # noqa: E402

PDF_PATH = REPO_ROOT / "Goa_Mandrem_Electoral_Roll_2027_Parts_1-48.pdf"

PART_RE = re.compile(r"Part\s+No\.?\s*:\s*(\d+)", re.IGNORECASE)
SECTION_RE = re.compile(r"Section\s+No\s+and\s+Name\s+(?:\d+\s*-\s*)?(.+)", re.IGNORECASE)
VILLAGE_RE = re.compile(r"Main\s+Town\s+or\s+Village\s*:\s*(.+)", re.IGNORECASE)
PIN_RE = re.compile(r"Pin\s*code\s*:\s*(\d{6})", re.IGNORECASE)
EXPECTED_TOTAL_RE = re.compile(
    r"(?:Net\s+Electors|Ending\s+Serial\s+No\.?).*?(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)",
    re.IGNORECASE | re.DOTALL,
)
SUMMARY_TOTAL_RE = re.compile(r"\n(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\n\1\s+\2\s+\3\s+\4")

# Match each elector card in extracted page text
CARD_RE = re.compile(
    r"(?:^|\n)\s*(\d{1,5})(?:\s+([A-Z0-9/]{6,20}))?\s*\n"
    r"(?:Photo\s*\n\s*(?:Available|Not\s*Available)\s*\n)?"
    r"Name\s*:\s*(.+?)\n"
    r"(Fathers\s+Name|Husbands\s+Name|Mothers\s+Name|Wifes\s+Name|Legal\s+Guardians?\s+Name|Others(?:\s+Name)?)\s*:\s*(.+?)\n"
    r"House\s+Number\s*:[ \t]*([^\n]*(?:\n(?!Age\s*:)[^\n]*)?)\n"
    r"Age\s*:\s*(\d{1,3})\s+Gender\s*:\s*(Male|Female|Third\s*Gender|Other)",
    re.IGNORECASE | re.DOTALL,
)


def _norm(s: str | None) -> str:
    if not s:
        return ""
    return " ".join(s.replace("\r", " ").replace("\n", " ").split()).strip()


def _normalize_relative_type(raw: str) -> str:
    low = _norm(raw).lower()
    if low.startswith("father"):
        return "Father"
    if low.startswith("husband"):
        return "Husband"
    if low.startswith("mother"):
        return "Mother"
    if low.startswith("wife"):
        return "Wife"
    if "guardian" in low:
        return "Legal Guardian"
    return "Other"


def _normalize_gender(raw: str) -> str:
    low = _norm(raw).lower()
    if low.startswith("male"):
        return "Male"
    if low.startswith("female"):
        return "Female"
    return "Third Gender"


def _build_address(house_no: str, section_name: str, village: str, pin: str) -> str:
    parts: list[str] = []
    h = _norm(house_no)
    if h and h not in ("-", "--", "NA", "N/A", "0"):
        if re.match(r"^(h\.?\s*no|house\s*no)", h, re.IGNORECASE):
            parts.append(h)
        else:
            parts.append(f"H.No. {h}")
    sec = _norm(section_name)
    if sec:
        parts.append(sec)
    elif village:
        parts.append(village)
    if pin and pin not in " ".join(parts):
        parts.append(pin)
    addr = ", ".join(parts)
    return (addr or "Mandrem, North Goa")[:400]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_env_db_url() -> str:
    url = os.environ.get("MAPU_DATABASE_URL")
    if url:
        return url
    env_file = REPO_ROOT / ".env.docker"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*MAPU_DATABASE_URL=(.*)$", line)
            if m:
                return m.group(1).strip()
    raise RuntimeError("MAPU_DATABASE_URL not found in environment or .env.docker")


def extract_pdf(pdf_path: Path) -> tuple[list[dict], dict[int, int], dict[int, list[str]]]:
    reader = PdfReader(str(pdf_path))
    total_pages = len(reader.pages)
    print(f"Opened PDF: {pdf_path.name} ({total_pages} pages)", flush=True)

    current_part: int | None = None
    part_village: dict[int, str] = {}
    part_pin: dict[int, str] = {}
    expected_totals: dict[int, int] = {}
    issues: dict[int, list[str]] = {}

    # Deduplicate by (part_number, serial_number) keeping latest parsed entry
    records_by_key: dict[tuple[int, int], dict] = {}

    t0 = time.time()
    for page_idx, page in enumerate(reader.pages):
        txt = page.extract_text() or ""
        part_m = PART_RE.search(txt)
        if part_m:
            current_part = int(part_m.group(1))

        if current_part is None:
            continue

        # Capture cover page metadata & expected totals
        if "Details of part and polling area" in txt or "NUMBER OF ELECTORS" in txt:
            vm = VILLAGE_RE.search(txt)
            if vm:
                part_village[current_part] = _norm(vm.group(1)).title()
            pm = PIN_RE.search(txt)
            if pm:
                part_pin[current_part] = pm.group(1)
            em = EXPECTED_TOTAL_RE.search(txt)
            if em:
                expected_totals[current_part] = int(em.group(6))
            elif "SUMMARY OF ELECTORS" in txt:
                sm = SUMMARY_TOTAL_RE.search(txt)
                if sm:
                    expected_totals[current_part] = int(sm.group(4))

        if "Name :" not in txt and "Name:" not in txt:
            continue

        sec_m = SECTION_RE.search(txt)
        section_name = _norm(sec_m.group(1)) if sec_m else ""
        village = part_village.get(current_part, "")
        pin = part_pin.get(current_part, "")

        # Strip footer lines so they never leak into last card
        body = re.split(r"\nSection\s+No\s+and\s+Name\s+", txt, maxsplit=1)[0]

        matches = list(CARD_RE.finditer(body))
        if not matches and "House Number" in body:
            issues.setdefault(current_part, []).append(
                f"Page {page_idx + 1}: contained 'House Number' but 0 cards matched regex."
            )

        for m in matches:
            serial_no = int(m.group(1))
            epic_raw = _norm(m.group(2)) if m.group(2) else None
            # Guard against accidentally capturing 'Photo' as EPIC
            if epic_raw and epic_raw.lower().startswith("photo"):
                epic_raw = None
            full_name = _norm(m.group(3))[:200]
            rel_type = _normalize_relative_type(m.group(4))
            rel_name = _norm(m.group(5))[:200]
            house_no = _norm(m.group(6))[:120]
            age = int(m.group(7))
            gender = _normalize_gender(m.group(8))
            address = _build_address(house_no, section_name, village, pin)

            records_by_key[(current_part, serial_no)] = {
                "part_number": current_part,
                "serial_number": serial_no,
                "full_name": full_name,
                "relative_type": rel_type,
                "relative_name": rel_name or None,
                "house_no": house_no or None,
                "section_name": section_name[:300] or None,
                "address": address,
                "age": age,
                "gender": gender,
                "epic_no": epic_raw[:40] if epic_raw else None,
            }

        if (page_idx + 1) % 200 == 0 or (page_idx + 1) == total_pages:
            print(
                f"  Parsed {page_idx + 1}/{total_pages} pages "
                f"({len(records_by_key)} electors so far, {time.time() - t0:.1f}s)...",
                flush=True,
            )

    return list(records_by_key.values()), expected_totals, issues


def load_into_postgres(
    records: list[dict],
    source_ref: str,
) -> dict[str, int]:
    db_url = _load_env_db_url()
    engine = create_engine(db_url)
    now = datetime.now(UTC)

    with Session(engine) as db:
        booth_rows = db.execute(
            text(
                "SELECT b.id, b.code FROM booths b "
                "JOIN constituencies c ON c.id = b.constituency_id "
                "WHERE c.code = 'AC-01-MANDREM'"
            )
        ).fetchall()
        booth_by_code: dict[str, UUID] = {code: bid for bid, code in booth_rows}
        if len(booth_by_code) != 48:
            raise RuntimeError(
                f"Expected 48 booths for AC-01-MANDREM in PostgreSQL, found {len(booth_by_code)}"
            )

        payloads: list[dict] = []
        skipped_parts: set[int] = set()
        for rec in records:
            part_no = rec["part_number"]
            b_code = f"AC01-{part_no:03d}"
            bid = booth_by_code.get(b_code)
            if bid is None:
                skipped_parts.add(part_no)
                continue
            payloads.append(
                {
                    "id": uuid4(),
                    "booth_id": bid,
                    "part_number": part_no,
                    "serial_number": rec["serial_number"],
                    "full_name": rec["full_name"],
                    "relative_name": rec["relative_name"],
                    "relative_type": rec["relative_type"],
                    "house_no": rec["house_no"],
                    "section_name": rec["section_name"],
                    "address": rec["address"],
                    "age": rec["age"],
                    "gender": rec["gender"],
                    "epic_no": rec["epic_no"],
                    "availability_status": "available",
                    "is_synthetic": False,
                    "source_reference": source_ref,
                    "created_at": now,
                    "updated_at": now,
                }
            )

        if skipped_parts:
            print(f"WARNING: Skipped unmapped part numbers: {sorted(skipped_parts)}")

        # Batch upsert on (booth_id, serial_number)
        batch_size = 1000
        for start in range(0, len(payloads), batch_size):
            batch = payloads[start : start + batch_size]
            stmt = pg_insert(BoothElector.__table__).values(batch)
            upsert_stmt = stmt.on_conflict_do_update(
                constraint="uq_booth_electors_booth_serial",
                set_={
                    "part_number": stmt.excluded.part_number,
                    "full_name": stmt.excluded.full_name,
                    "relative_name": stmt.excluded.relative_name,
                    "relative_type": stmt.excluded.relative_type,
                    "house_no": stmt.excluded.house_no,
                    "section_name": stmt.excluded.section_name,
                    "address": stmt.excluded.address,
                    "age": stmt.excluded.age,
                    "gender": stmt.excluded.gender,
                    "epic_no": stmt.excluded.epic_no,
                    "is_synthetic": stmt.excluded.is_synthetic,
                    "source_reference": stmt.excluded.source_reference,
                    "updated_at": stmt.excluded.updated_at,
                },
            )
            db.execute(upsert_stmt)
        db.commit()

        counts_rows = db.execute(
            text(
                "SELECT b.code, COUNT(e.id) FROM booths b "
                "JOIN constituencies c ON c.id = b.constituency_id "
                "LEFT JOIN booth_electors e ON e.booth_id = b.id "
                "WHERE c.code = 'AC-01-MANDREM' "
                "GROUP BY b.code ORDER BY b.code"
            )
        ).fetchall()
        counts_by_booth = {code: int(cnt) for code, cnt in counts_rows}

    engine.dispose()
    return counts_by_booth


def main() -> None:
    if not PDF_PATH.exists():
        raise FileNotFoundError(f"Electoral roll PDF not found at {PDF_PATH}")

    sha = _sha256_file(PDF_PATH)
    source_ref = f"{PDF_PATH.name} (sha256:{sha[:16]})"
    print(f"Source: {source_ref}", flush=True)

    records, expected_totals, issues = extract_pdf(PDF_PATH)
    print(f"\nExtraction complete: {len(records)} unique electors parsed.", flush=True)

    counts_by_booth = load_into_postgres(records, source_ref)
    total_loaded = sum(counts_by_booth.values())
    print(f"\n=== POSTGRESQL VALIDATION SUMMARY ===")
    print(f"Total electors stored in public.booth_electors: {total_loaded}")
    print(f"Total expected from PDF cover/summary pages:    {sum(expected_totals.values())}")

    mismatches = []
    print("\nBooth-wise counts (all 48 booths):")
    for part_no in range(1, 49):
        b_code = f"AC01-{part_no:03d}"
        loaded = counts_by_booth.get(b_code, 0)
        exp = expected_totals.get(part_no)
        diff_str = ""
        if exp is not None and loaded != exp:
            diff_str = f"  <-- MISMATCH (expected {exp}, delta {loaded - exp:+d})"
            mismatches.append((b_code, loaded, exp))
        elif exp is None:
            diff_str = "  (no cover total parsed)"
        print(f"  {b_code} (Part {part_no:02d}): {loaded:4d}{diff_str}")

    if mismatches:
        print(f"\nBooths with count mismatch ({len(mismatches)}): {mismatches}")
    else:
        print("\nALL 48 BOOTHS MATCH PDF EXPECTED TOTALS EXACTLY (0 mismatches)!")

    if issues:
        print("\nExtraction warnings:")
        for part_no, msgs in sorted(issues.items()):
            for msg in msgs:
                print(f"  Part {part_no}: {msg}")


if __name__ == "__main__":
    main()
