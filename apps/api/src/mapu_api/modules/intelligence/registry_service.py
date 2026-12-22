"""PostgreSQL-authoritative constituency overview and booth registry services.

These services answer exact questions (counts, records, provenance). They never use semantic
retrieval and never convert missing data into zero.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.modules.assignments.formatting import format_short_booth_address
from mapu_api.modules.assignments.models import Assignment, BoothElector, HouseholdReference
from mapu_api.modules.intelligence.schemas import (
    BoothRegistryItem,
    BoothRegistryResponse,
    BoothRegistrySummary,
    ConstituencyOperationalSummary,
    ConstituencyOverviewItem,
    ConstituencyOverviewResponse,
)
from mapu_api.modules.intelligence.services import get_elector_summary_report
from mapu_api.modules.organisation.models import Booth, Constituency, ElectionEvent
from mapu_api.modules.surveys.models import Visit

STRUCTURALLY_UNAVAILABLE_FIELDS = [
    "state",
    "district",
    "polling_station_location_description",
    "booth_coordinates",
    "booth_level_elector_aggregates",
]


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def constituency_ids_for_booths(db: Session, booth_ids: set[UUID]) -> set[UUID]:
    if not booth_ids:
        return set()
    return set(db.scalars(select(Booth.constituency_id).where(Booth.id.in_(booth_ids))))


def get_constituency_overview(
    db: Session,
    *,
    allowed_constituency_ids: set[UUID],
    constituency_id: UUID | None = None,
) -> ConstituencyOverviewResponse:
    now = datetime.now(UTC)
    target_ids = (
        {constituency_id} & allowed_constituency_ids
        if constituency_id
        else allowed_constituency_ids
    )
    if not target_ids:
        return ConstituencyOverviewResponse(status="unavailable", generated_at=now, items=[])

    constituencies = list(
        db.scalars(
            select(Constituency).where(Constituency.id.in_(target_ids)).order_by(Constituency.code)
        )
    )
    items: list[ConstituencyOverviewItem] = []
    for c in constituencies:
        booth_stats = db.execute(
            select(
                func.count(Booth.id),
                func.count(Booth.id).filter(Booth.status == "active"),
                func.count(Booth.source_reference),
                func.max(Booth.updated_at),
            ).where(Booth.constituency_id == c.id)
        ).one()
        booth_total, booth_active, booth_sourced, last_updated = booth_stats

        refs_total = int(
            db.scalar(
                select(func.count(HouseholdReference.id))
                .join(Booth, Booth.id == HouseholdReference.booth_id)
                .where(Booth.constituency_id == c.id)
            )
            or 0
        )
        assign_stats = db.execute(
            select(
                func.count(Assignment.id),
                func.count(Assignment.id).filter(
                    Assignment.status.in_(("assigned", "in_progress"))
                ),
                func.count(func.distinct(Assignment.booth_id)).filter(
                    Assignment.status.in_(("assigned", "in_progress"))
                ),
            )
            .join(Booth, Booth.id == Assignment.booth_id)
            .where(Booth.constituency_id == c.id)
        ).one()
        visits_submitted = int(
            db.scalar(
                select(func.count(Visit.id))
                .join(HouseholdReference, HouseholdReference.id == Visit.household_reference_id)
                .join(Booth, Booth.id == HouseholdReference.booth_id)
                .where(Booth.constituency_id == c.id, Visit.status == "submitted")
            )
            or 0
        )
        elector = get_elector_summary_report(
            db, allowed_constituency_ids={c.id}, constituency_id=c.id
        )
        years = sorted(
            db.scalars(
                select(ElectionEvent.election_year).where(ElectionEvent.constituency_id == c.id)
            ),
            reverse=True,
        )
        unavailable = list(STRUCTURALLY_UNAVAILABLE_FIELDS)
        if elector.latest is None:
            unavailable.append("constituency_elector_summary")
        items.append(
            ConstituencyOverviewItem(
                constituency_id=c.id,
                code=c.code,
                name=c.name,
                status=c.status,
                source_reference=c.source_reference,
                booth_count=int(booth_total),
                active_booth_count=int(booth_active),
                booths_with_source_reference=int(booth_sourced),
                coordinate_status="unavailable",
                registry_last_updated_at=last_updated,
                elector_summary=elector.latest,
                historical_event_years=years,
                operational=ConstituencyOperationalSummary(
                    household_references_total=refs_total,
                    assignments_total=int(assign_stats[0]),
                    active_assignments=int(assign_stats[1]),
                    booths_with_active_assignments=int(assign_stats[2]),
                    visits_submitted=visits_submitted,
                    activity_status="records_present"
                    if (refs_total or assign_stats[0] or visits_submitted)
                    else "no_records",
                ),
                unavailable_fields=unavailable,
            )
        )
    return ConstituencyOverviewResponse(status="available", generated_at=now, items=items)


def get_booth_registry(
    db: Session,
    *,
    allowed_constituency_ids: set[UUID],
    constituency_id: UUID | None = None,
    q: str | None = None,
    status: str | None = None,
    verification: str | None = None,
    limit: int = 25,
    offset: int = 0,
) -> BoothRegistryResponse:
    target_ids = (
        {constituency_id} & allowed_constituency_ids
        if constituency_id
        else allowed_constituency_ids
    )
    empty_summary = BoothRegistrySummary(
        total=0,
        active=0,
        with_source_reference=0,
        without_source_reference=0,
        without_verified_coordinates=0,
    )
    if not target_ids:
        return BoothRegistryResponse(
            items=[], total=0, limit=limit, offset=offset, summary=empty_summary
        )

    base = (
        select(Booth, Constituency.code)
        .join(Constituency, Constituency.id == Booth.constituency_id)
        .where(Booth.constituency_id.in_(target_ids))
    )
    if status in ("active", "inactive"):
        base = base.where(Booth.status == status)
    if verification == "source_referenced":
        base = base.where(Booth.source_reference.is_not(None))
    elif verification == "unreferenced":
        base = base.where(Booth.source_reference.is_(None))
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        base = base.where(
            Booth.code.ilike(pattern, escape="\\") | Booth.display_name.ilike(pattern, escape="\\")
        )

    total = int(db.scalar(select(func.count()).select_from(base.order_by(None).subquery())) or 0)
    rows = db.execute(
        base.order_by(Constituency.code, Booth.code, Booth.id).offset(offset).limit(limit)
    ).all()
    page_booth_ids = [b.id for b, _ in rows]
    elector_counts: dict[UUID, int] = (
        {
            bid: int(cnt)
            for bid, cnt in db.execute(
                select(BoothElector.booth_id, func.count(BoothElector.id))
                .where(BoothElector.booth_id.in_(page_booth_ids))
                .group_by(BoothElector.booth_id)
            ).all()
        }
        if page_booth_ids
        else {}
    )
    items = [
        BoothRegistryItem(
            booth_id=b.id,
            constituency_id=b.constituency_id,
            constituency_code=code,
            code=b.code,
            display_name=b.display_name,
            booth_short=format_short_booth_address(b.code, b.display_name),
            elector_count=elector_counts.get(b.id, 0),
            status=b.status,
            source_reference=b.source_reference,
            verification_status="source_referenced" if b.source_reference else "unreferenced",
            updated_at=b.updated_at,
        )
        for b, code in rows
    ]
    agg = db.execute(
        select(
            func.count(Booth.id),
            func.count(Booth.id).filter(Booth.status == "active"),
            func.count(Booth.source_reference),
        ).where(Booth.constituency_id.in_(target_ids))
    ).one()
    total_electors = int(
        db.scalar(
            select(func.count(BoothElector.id))
            .join(Booth, Booth.id == BoothElector.booth_id)
            .where(Booth.constituency_id.in_(target_ids))
        )
        or 0
    )
    summary = BoothRegistrySummary(
        total=int(agg[0]),
        active=int(agg[1]),
        with_source_reference=int(agg[2]),
        without_source_reference=int(agg[0]) - int(agg[2]),
        without_verified_coordinates=int(agg[0]),
        total_electors=total_electors,
    )
    return BoothRegistryResponse(
        items=items, total=total, limit=limit, offset=offset, summary=summary
    )
