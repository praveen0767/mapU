"""Extract party cadre members from D:\\mapU\\PARCEM.pdf (or any similar Mandrem cadre PDF)
and upsert idempotently into PostgreSQL `public.cadre_members`.

Usage:
    uv run --project apps/api python scripts/import_cadre_list.py
"""

from __future__ import annotations

import hashlib
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from pypdf import PdfReader
from sqlalchemy import create_engine, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "apps" / "api" / "src"))

from mapu_api.modules.assignments.formatting import format_voter_name  # noqa: E402
from mapu_api.modules.organisation.models import CadreMember  # noqa: E402

PDF_PATH = REPO_ROOT / "PARCEM.pdf"

VILLAGE_BOOTH_RE = re.compile(r"^([A-Za-z][A-Za-z\s]+?)\s+(\d{1,3})$")
SERIAL_ONLY_RE = re.compile(r"^(\d{1,4})$")
INLINE_ROW_RE = re.compile(r"^(\d{1,4})\s+(.+?)\s+(\d{10})$")
NAME_PHONE_RE = re.compile(r"^(.+?)\s+(\d{10})$")


def _load_db_url() -> str:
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


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_cadre_pdf(pdf_path: Path) -> list[dict]:
    reader = PdfReader(str(pdf_path))
    current_village: str | None = None
    current_booth_no: int | None = None
    pending_serial: int | None = None
    records: list[dict] = []

    for page in reader.pages:
        txt = page.extract_text() or ""
        for raw_line in txt.splitlines():
            line = " ".join(raw_line.split()).strip()
            if not line:
                continue
            if line.upper().startswith("MANDREM CONSTITUENCY") or line.startswith("Sr. No."):
                continue

            m_ser = SERIAL_ONLY_RE.match(line)
            if m_ser:
                pending_serial = int(m_ser.group(1))
                continue

            m_vb = VILLAGE_BOOTH_RE.match(line)
            if m_vb and not re.search(r"\d{10}", line):
                current_village = " ".join(m_vb.group(1).split()).strip().title()
                current_booth_no = int(m_vb.group(2))
                continue

            m_inline = INLINE_ROW_RE.match(line)
            if m_inline:
                sr = int(m_inline.group(1))
                name = format_voter_name(m_inline.group(2)) or m_inline.group(2).strip()
                phone = m_inline.group(3).strip()
                if current_village is None or current_booth_no is None:
                    raise RuntimeError(f"Row {sr} appeared before Village/Booth header")
                records.append(
                    {
                        "serial_number": sr,
                        "village": current_village,
                        "booth_number": current_booth_no,
                        "full_name": name,
                        "phone_number": phone,
                    }
                )
                pending_serial = None
                continue

            m_np = NAME_PHONE_RE.match(line)
            if m_np and pending_serial is not None:
                name = format_voter_name(m_np.group(1)) or m_np.group(1).strip()
                phone = m_np.group(2).strip()
                if current_village is None or current_booth_no is None:
                    raise RuntimeError(f"Row {pending_serial} appeared before Village/Booth header")
                records.append(
                    {
                        "serial_number": pending_serial,
                        "village": current_village,
                        "booth_number": current_booth_no,
                        "full_name": name,
                        "phone_number": phone,
                    }
                )
                pending_serial = None
                continue

    return records


def main() -> None:
    if not PDF_PATH.exists():
        raise FileNotFoundError(f"Cadre PDF not found at {PDF_PATH}")

    sha = _sha256_file(PDF_PATH)
    source_ref = f"{PDF_PATH.name} (sha256:{sha[:16]})"
    records = parse_cadre_pdf(PDF_PATH)
    print(f"Parsed {len(records)} cadre members from {PDF_PATH.name}")

    engine = create_engine(_load_db_url())
    now = datetime.now(UTC)

    with Session(engine) as db:
        const_id = db.execute(
            text("SELECT id FROM constituencies WHERE code = 'AC-01-MANDREM'")
        ).scalar_one()
        booth_rows = db.execute(
            text("SELECT id, code FROM booths WHERE constituency_id = :cid"),
            {"cid": const_id},
        ).fetchall()
        booth_by_code: dict[str, UUID] = {code: bid for bid, code in booth_rows}

        payloads = []
        for rec in records:
            b_code = f"AC01-{rec['booth_number']:03d}"
            bid = booth_by_code.get(b_code)
            if bid is None:
                raise RuntimeError(f"Booth {b_code} not found in PostgreSQL")
            payloads.append(
                {
                    "id": uuid4(),
                    "constituency_id": const_id,
                    "booth_id": bid,
                    "booth_number": rec["booth_number"],
                    "serial_number": rec["serial_number"],
                    "full_name": rec["full_name"],
                    "village": rec["village"],
                    "phone_number": rec["phone_number"],
                    "source_reference": source_ref,
                    "created_at": now,
                    "updated_at": now,
                }
            )

        stmt = pg_insert(CadreMember.__table__).values(payloads)
        upsert = stmt.on_conflict_do_update(
            constraint="uq_cadre_members_booth_name_phone",
            set_={
                "serial_number": stmt.excluded.serial_number,
                "village": stmt.excluded.village,
                "booth_number": stmt.excluded.booth_number,
                "source_reference": stmt.excluded.source_reference,
                "updated_at": stmt.excluded.updated_at,
            },
        )
        db.execute(upsert)
        db.commit()

        summary = db.execute(
            text(
                "SELECT b.code, c.village, COUNT(c.id) "
                "FROM cadre_members c JOIN booths b ON b.id = c.booth_id "
                "GROUP BY b.code, c.village ORDER BY b.code"
            )
        ).fetchall()
        total = sum(int(r[2]) for r in summary)
        print(f"Total cadre_members stored in PostgreSQL: {total}")
        for b_code, vil, cnt in summary:
            print(f"  {b_code} ({vil}): {cnt}")

    engine.dispose()


if __name__ == "__main__":
    main()
