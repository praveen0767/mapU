"""Bounded, source-traceable booth registry import and validation."""

from dataclasses import dataclass, field
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.modules.organisation.models import Booth, Constituency


@dataclass(frozen=True)
class BoothRegistryEntry:
    booth_number: int
    code: str
    display_name: str
    source_reference: str


@dataclass
class ImportValidationReport:
    constituency_code: str
    expected_count: int | None
    received_count: int
    created_count: int = 0
    unchanged_count: int = 0
    missing_booth_numbers: list[int] = field(default_factory=list)
    duplicate_codes: list[str] = field(default_factory=list)
    conflicting_records: list[str] = field(default_factory=list)
    status: Literal["VERIFIED", "PARTIAL", "BLOCKED"] = "VERIFIED"
    notes: list[str] = field(default_factory=list)


def import_booth_registry(
    db: Session,
    *,
    constituency_code: str,
    constituency_name: str,
    constituency_source: str,
    entries: list[BoothRegistryEntry],
    expected_count: int | None = None,
) -> ImportValidationReport:
    """Validate and idempotently import non-identifying official booth metadata."""
    norm_c_code = constituency_code.strip().upper()
    report = ImportValidationReport(
        constituency_code=norm_c_code,
        expected_count=expected_count,
        received_count=len(entries),
    )

    if not entries:
        report.status = "BLOCKED"
        report.notes.append("No booth entries supplied; cannot verify constituency inventory.")
        return report

    seen_codes: set[str] = set()
    seen_numbers: set[int] = set()
    for entry in entries:
        c = entry.code.strip().upper()
        if c in seen_codes:
            report.duplicate_codes.append(c)
        seen_codes.add(c)
        seen_numbers.add(entry.booth_number)

    if report.duplicate_codes:
        report.status = "BLOCKED"
        report.notes.append("Duplicate booth codes detected in input.")
        return report

    if expected_count is not None:
        expected_set = set(range(1, expected_count + 1))
        missing = sorted(expected_set - seen_numbers)
        if missing:
            report.missing_booth_numbers = missing
            report.status = "PARTIAL"
            report.notes.append(
                f"Expected {expected_count} booths; missing {len(missing)} booth number(s)."
            )
        if len(entries) != expected_count:
            report.status = "PARTIAL"
            report.notes.append(f"Received {len(entries)} entries, expected {expected_count}.")

    constituency = db.scalar(select(Constituency).where(Constituency.code == norm_c_code))
    if constituency is None:
        constituency = Constituency(
            code=norm_c_code,
            name=constituency_name.strip(),
            status="active",
            source_reference=constituency_source,
        )
        db.add(constituency)
        db.flush()
    elif constituency.source_reference and constituency.source_reference != constituency_source:
        report.conflicting_records.append(
            f"Constituency {norm_c_code} has existing source_reference '{constituency.source_reference}'."
        )
        report.status = "BLOCKED"
        return report

    existing_booths = {
        b.code: b for b in db.scalars(select(Booth).where(Booth.constituency_id == constituency.id))
    }

    for entry in entries:
        b_code = entry.code.strip().upper()
        existing = existing_booths.get(b_code)
        if existing is not None:
            if existing.display_name != entry.display_name.strip() or (
                existing.source_reference and existing.source_reference != entry.source_reference
            ):
                report.conflicting_records.append(
                    f"Booth {b_code} conflicts with existing record '{existing.display_name}'."
                )
                report.status = "BLOCKED"
                return report
            report.unchanged_count += 1
        else:
            db.add(
                Booth(
                    constituency_id=constituency.id,
                    code=b_code,
                    display_name=entry.display_name.strip(),
                    status="active",
                    source_reference=entry.source_reference,
                )
            )
            report.created_count += 1

    db.commit()
    return report
