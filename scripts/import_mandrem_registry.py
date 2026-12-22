"""Idempotent importer for verified Mandrem (AC-01) non-personal booth registry & election metadata.

Reads validated JSON from `data/reference/mandrem/processed/` and imports:
1. All 48 verified official polling stations into `constituencies` and `booths` via `import_booth_registry`.
2. Verified constituency-level `election_events` metadata (2012, 2017, 2022) without fabricating
   booth-level results where 2022 Form 20 is scanned or 2012/2017 used a pre-split 46-booth numbering.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from mapu_api.core.database import SessionLocal
from mapu_api.modules.imports.models import ImportBatch
from mapu_api.modules.organisation.models import (
    Constituency,
    ConstituencyElectorSummary,
    ElectionEvent,
)
from mapu_api.modules.organisation.registry import BoothRegistryEntry, import_booth_registry

REPO_ROOT = Path(__file__).resolve().parents[1]
PROC_DIR = REPO_ROOT / "data" / "reference" / "mandrem" / "processed"
MANIFEST_PATH = REPO_ROOT / "data" / "reference" / "mandrem" / "manifests" / "sources.json"


def run_import() -> None:
    if SessionLocal is None:
        raise RuntimeError("MAPU_DATABASE_URL must be configured before importing.")

    registry_data = json.loads(
        (PROC_DIR / "mandrem_booth_registry.json").read_text(encoding="utf-8")
    )
    f2017_data = json.loads((PROC_DIR / "mandrem_2017_form20.json").read_text(encoding="utf-8"))
    f2012_data = json.loads((PROC_DIR / "mandrem_2012_form20.json").read_text(encoding="utf-8"))
    manifest = {
        item["filename"]: item
        for item in json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    }

    source_ref = (
        f"{registry_data['source_url']} "
        f"({registry_data['roll_publication']}, sha256:{registry_data['source_sha256']})"
    )
    entries = [
        BoothRegistryEntry(
            booth_number=int(b["booth_number"]),
            code=b["booth_code"],
            display_name=b["polling_station_name"],
            source_reference=source_ref,
        )
        for b in registry_data["booths"]
    ]

    db = SessionLocal()
    try:
        report = import_booth_registry(
            db,
            constituency_code=registry_data["constituency_code"],
            constituency_name=registry_data["constituency_name"],
            constituency_source=source_ref,
            entries=entries,
            expected_count=int(registry_data["expected_booth_count"]),
        )
        print(
            f"BOOTH_IMPORT: status={report.status} received={report.received_count} "
            f"created={report.created_count} unchanged={report.unchanged_count} "
            f"missing={report.missing_booth_numbers} duplicates={report.duplicate_codes} "
            f"conflicts={report.conflicting_records}"
        )
        if report.status != "VERIFIED":
            raise RuntimeError(f"Expected VERIFIED booth import, got {report.status}: {report.notes}")

        constituency = db.scalar(
            select(Constituency).where(Constituency.code == registry_data["constituency_code"])
        )
        assert constituency is not None

        # Upsert verified constituency-level election_events (no fabricated 2022 totals)
        f2022_turnout = manifest["goa_2022_voter_turnout.pdf"]
        events_spec = [
            {
                "election_year": 2012,
                "election_type": "general_assembly",
                "title": "Elections to Goa Legislative Assembly 2012 (1 - Mandrem)",
                "source_reference": f2012_data["source_url"],
                "source_sha256": f2012_data["source_sha256"],
                "total_electors": int(f2012_data["total_electors"]),
                "total_votes_polled": int(
                    f2012_data["reconciliation"]["grand_total_votes_polled"]
                ),
            },
            {
                "election_year": 2017,
                "election_type": "general_assembly",
                "title": "General Elections to Legislative Assembly of Goa 2017 (1 - Mandrem)",
                "source_reference": f2017_data["source_url"],
                "source_sha256": f2017_data["source_sha256"],
                "total_electors": int(f2017_data["total_electors"]),
                "total_votes_polled": int(
                    f2017_data["reconciliation"]["grand_total_votes_polled"]
                ),
            },
            {
                "election_year": 2022,
                "election_type": "general_assembly",
                "title": "General Elections to Legislative Assembly of Goa 2022 (1 - Mandrem)",
                "source_reference": f2022_turnout["url"],
                "source_sha256": f2022_turnout["sha256"],
                "total_electors": 32723,
                "total_votes_polled": None,  # 2022 Form 20 PDF is scanned/unreadable; never fabricate
            },
        ]

        created_events = 0
        unchanged_events = 0
        for spec in events_spec:
            existing = db.scalar(
                select(ElectionEvent).where(
                    ElectionEvent.constituency_id == constituency.id,
                    ElectionEvent.election_year == spec["election_year"],
                    ElectionEvent.election_type == spec["election_type"],
                )
            )
            if existing is None:
                db.add(ElectionEvent(constituency_id=constituency.id, **spec))
                created_events += 1
            else:
                unchanged_events += 1

        db.commit()
        print(
            f"ELECTION_EVENTS: created={created_events} unchanged={unchanged_events} "
            f"(booth_election_results=0; 2022 Form 20 scanned/BLOCKED, 2012/2017 pre-split 46-booth reconciled in CSV/JSON)"
        )

        # Upsert verified ConstituencyElectorSummary (Draft Roll 2027) preserving snapshot history
        agg = registry_data["aggregate_electors"]
        male_cnt = int(agg["male"])
        female_cnt = int(agg["female"])
        tg_cnt = int(agg["third_gender"])
        total_cnt = int(agg["total"])
        if male_cnt + female_cnt + tg_cnt != total_cnt:
            raise ValueError(
                f"Elector arithmetic mismatch: {male_cnt} + {female_cnt} + {tg_cnt} != {total_cnt}"
            )
        draft_manifest = manifest["ceo_goa_polling_station_voter_count.html"]
        existing_summary = db.scalar(
            select(ConstituencyElectorSummary).where(
                ConstituencyElectorSummary.constituency_id == constituency.id,
                ConstituencyElectorSummary.roll_year == int(draft_manifest["election_year"]),
                ConstituencyElectorSummary.roll_type == "draft",
                ConstituencyElectorSummary.source_sha256 == registry_data["source_sha256"],
            )
        )
        if existing_summary is None:
            db.add(
                ConstituencyElectorSummary(
                    constituency_id=constituency.id,
                    roll_year=int(draft_manifest["election_year"]),
                    roll_type="draft",
                    publication_date=registry_data["roll_publication"],
                    total_electors=total_cnt,
                    male_electors=male_cnt,
                    female_electors=female_cnt,
                    third_gender_electors=tg_cnt,
                    publisher=draft_manifest["publisher"],
                    source_url=registry_data["source_url"],
                    source_sha256=registry_data["source_sha256"],
                    retrieval_date=datetime.fromisoformat(draft_manifest["retrieval_date"]),
                    verification_status="verified",
                )
            )
            db.commit()
            print(
                f"ELECTOR_SUMMARY: created=1 unchanged=0 "
                f"(Draft Roll {draft_manifest['election_year']}: total={total_cnt}, M={male_cnt}, F={female_cnt}, TG={tg_cnt})"
            )
        else:
            print(
                f"ELECTOR_SUMMARY: created=0 unchanged=1 "
                f"(Draft Roll {draft_manifest['election_year']}: total={existing_summary.total_electors})"
            )

        # Record idempotent COMPLETED ImportBatch provenance for booth_registry & elector_summary
        for ds_type, row_cnt, note in (
            (
                "booth_registry",
                len(entries),
                "Verified 48-booth Mandrem directory imported from official CEO Goa publication.",
            ),
            (
                "elector_summary",
                1,
                f"Verified Draft Roll 2027 constituency elector summary ({total_cnt:,} total).",
            ),
        ):
            exists_b = db.scalar(
                select(ImportBatch).where(
                    ImportBatch.constituency_id == constituency.id,
                    ImportBatch.dataset_type == ds_type,
                    ImportBatch.source_sha256 == registry_data["source_sha256"],
                    ImportBatch.status == "COMPLETED",
                )
            )
            if exists_b is None:
                ret_dt = datetime.fromisoformat(draft_manifest["retrieval_date"])
                db.add(
                    ImportBatch(
                        dataset_type=ds_type,
                        constituency_id=constituency.id,
                        source_authority=draft_manifest["publisher"],
                        source_revision=registry_data["roll_publication"],
                        source_url=registry_data["source_url"],
                        source_sha256=registry_data["source_sha256"],
                        filename=draft_manifest["filename"],
                        status="COMPLETED",
                        rows_received=row_cnt,
                        rows_accepted=row_cnt,
                        rows_rejected=0,
                        duplicate_rows=0,
                        missing_required=0,
                        invalid_references=0,
                        reconciliation_note=note,
                        created_at=ret_dt,
                        completed_at=ret_dt,
                    )
                )
        db.commit()
        print("IMPORT_BATCHES: provenance synchronized idempotently.")
    finally:
        db.close()


if __name__ == "__main__":
    run_import()
