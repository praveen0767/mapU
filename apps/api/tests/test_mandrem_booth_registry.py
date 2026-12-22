import pytest
from sqlalchemy.orm import Session

from mapu_api.modules.organisation.registry import (
    BoothRegistryEntry,
    import_booth_registry,
)

pytestmark = pytest.mark.integration


def test_booth_registry_import_idempotent_and_validation(db_session: Session) -> None:
    entries = [
        BoothRegistryEntry(
            booth_number=19,
            code="AC01-019",
            display_name="Government Primary School, Naikwada, Mandrem",
            source_reference="CEO Goa AC-01 Mandrem",
        ),
        BoothRegistryEntry(
            booth_number=20,
            code="AC01-020",
            display_name="Ramakant D. Khalap High School, Madhalamaj, Mandrem",
            source_reference="CEO Goa AC-01 Mandrem",
        ),
    ]

    # Partial inventory (2 of 48) is flagged as PARTIAL, never fabricated
    r1 = import_booth_registry(
        db_session,
        constituency_code="AC-01-MANDREM-SYN",
        constituency_name="1 - Mandrem",
        constituency_source="https://ceogoa.nic.in",
        entries=entries,
        expected_count=48,
    )
    assert r1.status == "PARTIAL"
    assert r1.created_count == 2
    assert len(r1.missing_booth_numbers) == 46

    # Safe rerun without duplicating records
    r2 = import_booth_registry(
        db_session,
        constituency_code="AC-01-MANDREM-SYN",
        constituency_name="1 - Mandrem",
        constituency_source="https://ceogoa.nic.in",
        entries=entries,
        expected_count=48,
    )
    assert r2.created_count == 0
    assert r2.unchanged_count == 2

    # Duplicate booth code in input is BLOCKED
    dup = import_booth_registry(
        db_session,
        constituency_code="AC-01-MANDREM-SYN",
        constituency_name="1 - Mandrem",
        constituency_source="https://ceogoa.nic.in",
        entries=[entries[0], entries[0]],
    )
    assert dup.status == "BLOCKED"
    assert dup.duplicate_codes == ["AC01-019"]

    # Conflicting display_name for existing booth is BLOCKED
    conflict = import_booth_registry(
        db_session,
        constituency_code="AC-01-MANDREM-SYN",
        constituency_name="1 - Mandrem",
        constituency_source="https://ceogoa.nic.in",
        entries=[
            BoothRegistryEntry(
                booth_number=19,
                code="AC01-019",
                display_name="Conflicting Name",
                source_reference="CEO Goa AC-01 Mandrem",
            )
        ],
    )
    assert conflict.status == "BLOCKED"
    assert len(conflict.conflicting_records) == 1
