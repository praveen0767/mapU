"""Geospatial service layer: PostgreSQL-backed boundaries, booth coordinates, shared operational metrics, and Admin verification."""

from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.assignments.formatting import (
    format_short_booth_address,
    format_voter_name,
    voter_search_matches,
)
from mapu_api.modules.assignments.models import Assignment, BoothElector, HouseholdReference
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.geospatial.geometry import (
    detect_duplicate_coordinate_groups,
    make_point_geojson,
    point_in_geojson_geometry,
    validate_geojson_polygon,
)
from mapu_api.modules.geospatial.models import (
    BoothGeospatialMetadata,
    ConstituencyGeospatialMetadata,
)
from mapu_api.modules.geospatial.schemas import (
    BoothCadreGeospatialOut,
    BoothCandidateCoordinateIn,
    BoothCandidateCoordinateOut,
    BoothGeospatialOut,
    BoothOperationalMapItemOut,
    BoothOperationalState,
    BoothRejectCoordinateIn,
    BoothVerifyCoordinateIn,
    BoothVoterListItemOut,
    BoothVoterListOut,
    BoothVoterSummaryOut,
    CadreGeospatialMemberOut,
    ConstituencyBoothsGeospatialOut,
    ConstituencyCadreGeospatialOut,
    ConstituencyElectorAggregateOut,
    ConstituencyGeometryOut,
    ConstituencyLayersOut,
    ConstituencyOperationalMapOut,
    DuplicateCoordinateGroupOut,
    GeographicQualityOut,
    MapLayerConfigOut,
    MapLayerLegendItemOut,
)
from mapu_api.modules.intelligence.repositories.aggregate_queries import (
    ACTIVE_ASSIGNMENT_STATUSES,
    period_filter,
    query_booth_operational_counts,
)
from mapu_api.modules.intelligence.services import get_elector_summary_report
from mapu_api.modules.organisation.models import (
    Booth,
    CadreMember,
    Constituency,
    User,
)
from mapu_api.modules.surveys.models import Visit


def _pct(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round((numerator / denominator) * 100.0, 1)


def _check_postgis_available(db: Session) -> bool:
    try:
        cnt = db.execute(
            text("SELECT count(*) FROM pg_available_extensions WHERE name = 'postgis'")
        ).scalar()
        return bool(cnt and int(cnt) > 0)
    except SQLAlchemyError:
        return False


def _user_names_map(db: Session, user_ids: set[UUID]) -> dict[UUID, str]:
    if not user_ids:
        return {}
    rows = db.execute(select(User.id, User.display_name).where(User.id.in_(user_ids))).all()
    return {uid: name for uid, name in rows}


def _compute_operational_state(
    *,
    total_references: int,
    assigned_references: int,
    pending_assignments: int,
    submitted_v1: int,
    eligible_v2: int,
    submitted_v2: int,
    draft_visits: int,
) -> BoothOperationalState:
    if total_references == 0 and assigned_references == 0:
        return "no_operational_data"
    if assigned_references == 0:
        return "unassigned"
    if (
        pending_assignments == 0
        and submitted_v1 > 0
        and (eligible_v2 == 0 or submitted_v2 >= eligible_v2)
    ):
        return "completed"
    if submitted_v1 > 0 or submitted_v2 > 0 or draft_visits > 0:
        return "in_progress"
    return "assigned"


def get_constituency_geometry(db: Session, constituency: Constituency) -> ConstituencyGeometryOut:
    meta = db.scalar(
        select(ConstituencyGeospatialMetadata).where(
            ConstituencyGeospatialMetadata.constituency_id == constituency.id
        )
    )
    if meta is None:
        return ConstituencyGeometryOut(
            constituency_id=constituency.id,
            constituency_code=constituency.code,
            constituency_name=constituency.name,
            feature_id=None,
            geometry_type=None,
            srid=4326,
            geometry=None,
            bbox=None,
            center=None,
            verification_status="unavailable",
            source=None,
            source_reference=constituency.source_reference,
            source_license=None,
            geometry_valid=False,
            validation_issues=["No boundary geometry loaded for this constituency in PostgreSQL."],
            verified_at=None,
            updated_at=constituency.updated_at,
        )

    valid, issues, calc_bbox = validate_geojson_polygon(meta.geometry_json)
    bbox = calc_bbox or [
        round(meta.bbox_min_lon, 6),
        round(meta.bbox_min_lat, 6),
        round(meta.bbox_max_lon, 6),
        round(meta.bbox_max_lat, 6),
    ]
    center = [
        round((bbox[0] + bbox[2]) / 2.0, 6),
        round((bbox[1] + bbox[3]) / 2.0, 6),
    ]
    return ConstituencyGeometryOut(
        constituency_id=constituency.id,
        constituency_code=constituency.code,
        constituency_name=constituency.name,
        feature_id=meta.feature_id,
        geometry_type=meta.geometry_type,
        srid=meta.srid,
        geometry=meta.geometry_json,
        bbox=bbox,
        center=center,
        verification_status=meta.verification_status,  # type: ignore[arg-type]
        source=meta.geometry_source,
        source_reference=meta.source_reference,
        source_license=meta.source_license,
        geometry_valid=valid,
        validation_issues=issues,
        verified_at=meta.verified_at,
        updated_at=meta.updated_at,
    )


def _load_booth_voter_summaries(
    db: Session, booth_ids: list[UUID], preview_limit: int = 8
) -> dict[UUID, BoothVoterSummaryOut]:
    if not booth_ids:
        return {}

    counts_map: dict[UUID, dict[str, int]] = {
        bid: {"total": 0, "male": 0, "female": 0, "other": 0} for bid in booth_ids
    }
    for bid, gender, cnt in db.execute(
        select(BoothElector.booth_id, BoothElector.gender, func.count(BoothElector.id))
        .where(BoothElector.booth_id.in_(booth_ids))
        .group_by(BoothElector.booth_id, BoothElector.gender)
    ):
        bucket = counts_map[bid]
        c_int = int(cnt)
        bucket["total"] += c_int
        g_norm = (gender or "").strip().lower()
        if g_norm in ("m", "male"):
            bucket["male"] += c_int
        elif g_norm in ("f", "female"):
            bucket["female"] += c_int
        else:
            bucket["other"] += c_int

    # Window query to fetch top N male and top N female voter names per booth in one round-trip
    male_names: dict[UUID, list[str]] = {bid: [] for bid in booth_ids}
    female_names: dict[UUID, list[str]] = {bid: [] for bid in booth_ids}
    rn_col = (
        func.row_number()
        .over(
            partition_by=(
                BoothElector.booth_id,
                func.lower(func.coalesce(BoothElector.gender, "")),
            ),
            order_by=BoothElector.serial_number.asc(),
        )
        .label("rn")
    )
    subq = (
        select(
            BoothElector.booth_id,
            BoothElector.gender,
            BoothElector.full_name,
            rn_col,
        )
        .where(BoothElector.booth_id.in_(booth_ids))
        .subquery()
    )
    for bid, gender, full_name in db.execute(
        select(subq.c.booth_id, subq.c.gender, subq.c.full_name).where(subq.c.rn <= preview_limit)
    ):
        cleaned = format_voter_name(full_name) or full_name
        g_norm = (gender or "").strip().lower()
        if g_norm in ("m", "male"):
            male_names[bid].append(cleaned)
        elif g_norm in ("f", "female"):
            female_names[bid].append(cleaned)

    return {
        bid: BoothVoterSummaryOut(
            total_voters=counts_map[bid]["total"],
            male_count=counts_map[bid]["male"],
            female_count=counts_map[bid]["female"],
            other_count=counts_map[bid]["other"],
            male_voter_names=male_names[bid],
            female_voter_names=female_names[bid],
        )
        for bid in booth_ids
    }


def get_booth_voters_page(
    db: Session,
    *,
    booth: Booth,
    gender: str | None = None,
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> BoothVoterListOut:
    male_cnt = 0
    female_cnt = 0
    for g_val, cnt in db.execute(
        select(BoothElector.gender, func.count(BoothElector.id))
        .where(BoothElector.booth_id == booth.id)
        .group_by(BoothElector.gender)
    ):
        g_norm = (g_val or "").strip().lower()
        if g_norm in ("m", "male"):
            male_cnt += int(cnt)
        elif g_norm in ("f", "female"):
            female_cnt += int(cnt)

    stmt = select(BoothElector).where(BoothElector.booth_id == booth.id)
    if gender and gender.strip().lower() in ("male", "m"):
        stmt = stmt.where(func.lower(func.coalesce(BoothElector.gender, "")).in_(("m", "male")))
    elif gender and gender.strip().lower() in ("female", "f"):
        stmt = stmt.where(func.lower(func.coalesce(BoothElector.gender, "")).in_(("f", "female")))
    all_rows = list(db.scalars(stmt.order_by(BoothElector.serial_number.asc())))
    if q and q.strip():
        all_rows = [
            r
            for r in all_rows
            if voter_search_matches(
                q,
                text_fields=(r.full_name, r.relative_name, r.house_no, r.address),
                identifier_fields=(r.epic_no, r.serial_number),
            )
        ]

    total = len(all_rows)
    rows = all_rows[offset : offset + limit]
    items = [
        BoothVoterListItemOut(
            id=r.id,
            serial_number=r.serial_number,
            full_name=format_voter_name(r.full_name) or r.full_name,
            gender=r.gender,
            age=r.age,
            relative_name=format_voter_name(r.relative_name) if r.relative_name else None,
            house_no=r.house_no,
        )
        for r in rows
    ]
    return BoothVoterListOut(
        booth_id=booth.id,
        booth_code=booth.code,
        polling_station_name=booth.display_name,
        total=total,
        male_count=male_cnt,
        female_count=female_cnt,
        limit=limit,
        offset=offset,
        items=items,
    )


def _serialize_booth_geospatial(
    booth: Booth,
    constituency_code: str,
    meta: BoothGeospatialMetadata | None,
    user_names: dict[UUID, str],
    boundary_geometry: dict | None,
    voter_summary: BoothVoterSummaryOut | None = None,
) -> BoothGeospatialOut:
    b_short = format_short_booth_address(booth.code, booth.display_name)
    v_sum = voter_summary or BoothVoterSummaryOut()
    if meta is None:
        return BoothGeospatialOut(
            booth_id=booth.id,
            constituency_id=booth.constituency_id,
            constituency_code=constituency_code,
            booth_code=booth.code,
            polling_station_name=booth.display_name,
            booth_short=b_short,
            status=booth.status,
            geometry_type="Point",
            srid=4326,
            geometry=None,
            longitude=None,
            latitude=None,
            coordinate_status="unavailable",
            coordinate_source=None,
            source_reference=None,
            booth_source_reference=booth.source_reference,
            within_constituency_boundary=None,
            candidate=None,
            voter_summary=v_sum,
            review_notes=None,
            verified_by_name=None,
            verified_at=None,
            updated_at=booth.updated_at,
        )

    is_verified = (
        meta.verification_status == "verified"
        and meta.longitude is not None
        and meta.latitude is not None
    )
    verified_geom = (
        meta.geometry_json or make_point_geojson(meta.longitude, meta.latitude)
        if is_verified and meta.longitude is not None and meta.latitude is not None
        else None
    )
    candidate_out: BoothCandidateCoordinateOut | None = None
    if meta.candidate_longitude is not None and meta.candidate_latitude is not None:
        cand_in_bound = (
            point_in_geojson_geometry(
                meta.candidate_longitude, meta.candidate_latitude, boundary_geometry
            )
            if boundary_geometry
            else None
        )
        candidate_out = BoothCandidateCoordinateOut(
            longitude=round(meta.candidate_longitude, 6),
            latitude=round(meta.candidate_latitude, 6),
            source=meta.candidate_source,
            source_reference=meta.candidate_source_reference,
            submitted_by_name=(
                user_names.get(meta.candidate_submitted_by) if meta.candidate_submitted_by else None
            ),
            submitted_at=meta.candidate_submitted_at,
            within_constituency_boundary=cand_in_bound,
        )

    return BoothGeospatialOut(
        booth_id=booth.id,
        constituency_id=booth.constituency_id,
        constituency_code=constituency_code,
        booth_code=booth.code,
        polling_station_name=booth.display_name,
        booth_short=b_short,
        status=booth.status,
        geometry_type=meta.geometry_type,
        srid=meta.srid,
        geometry=verified_geom,
        longitude=round(meta.longitude, 6) if is_verified and meta.longitude is not None else None,
        latitude=round(meta.latitude, 6) if is_verified and meta.latitude is not None else None,
        coordinate_status=meta.verification_status,  # type: ignore[arg-type]
        coordinate_source=meta.coordinate_source if is_verified else None,
        source_reference=meta.source_reference if is_verified else None,
        booth_source_reference=booth.source_reference,
        within_constituency_boundary=meta.within_constituency_boundary,
        candidate=candidate_out,
        voter_summary=v_sum,
        review_notes=meta.review_notes,
        verified_by_name=(
            user_names.get(meta.verified_by_user_id) if meta.verified_by_user_id else None
        ),
        verified_at=meta.verified_at,
        updated_at=meta.updated_at,
    )


def get_constituency_booths_geospatial(
    db: Session,
    *,
    constituency: Constituency,
    scoped_booth_ids: set[UUID],
) -> ConstituencyBoothsGeospatialOut:
    booths = list(
        db.scalars(
            select(Booth)
            .where(Booth.constituency_id == constituency.id, Booth.id.in_(scoped_booth_ids))
            .order_by(Booth.code)
        )
    )
    booth_ids = [b.id for b in booths]
    meta_rows = (
        list(
            db.scalars(
                select(BoothGeospatialMetadata).where(
                    BoothGeospatialMetadata.booth_id.in_(booth_ids)
                )
            )
        )
        if booth_ids
        else []
    )
    meta_by_booth = {m.booth_id: m for m in meta_rows}
    const_geo = db.scalar(
        select(ConstituencyGeospatialMetadata).where(
            ConstituencyGeospatialMetadata.constituency_id == constituency.id
        )
    )
    boundary_geom = const_geo.geometry_json if const_geo else None

    user_ids: set[UUID] = set()
    for m in meta_rows:
        if m.verified_by_user_id:
            user_ids.add(m.verified_by_user_id)
        if m.candidate_submitted_by:
            user_ids.add(m.candidate_submitted_by)
    user_names = _user_names_map(db, user_ids)
    voter_summaries = _load_booth_voter_summaries(db, booth_ids, preview_limit=8)

    items = [
        _serialize_booth_geospatial(
            b,
            constituency.code,
            meta_by_booth.get(b.id),
            user_names,
            boundary_geom,
            voter_summaries.get(b.id),
        )
        for b in booths
    ]

    verified_count = sum(1 for x in items if x.coordinate_status == "verified")
    candidate_count = sum(1 for x in items if x.coordinate_status == "candidate")
    unavailable_count = sum(1 for x in items if x.coordinate_status == "unavailable")
    rejected_count = sum(1 for x in items if x.coordinate_status == "rejected")

    return ConstituencyBoothsGeospatialOut(
        constituency_id=constituency.id,
        constituency_code=constituency.code,
        constituency_name=constituency.name,
        total_booths=len(items),
        verified_count=verified_count,
        candidate_count=candidate_count,
        unavailable_count=unavailable_count,
        rejected_count=rejected_count,
        booths=items,
    )


def get_constituency_operational_map(
    db: Session,
    *,
    constituency: Constituency,
    scoped_booth_ids: set[UUID],
    period_start: date | None = None,
    period_end: date | None = None,
) -> ConstituencyOperationalMapOut:
    now = datetime.now(UTC)
    booths = list(
        db.scalars(
            select(Booth)
            .where(Booth.constituency_id == constituency.id, Booth.id.in_(scoped_booth_ids))
            .order_by(Booth.code)
        )
    )
    booth_map = {b.id: b for b in booths}
    counts = query_booth_operational_counts(
        db,
        booth_ids=set(booth_map.keys()),
        constituency_id=constituency.id,
        start=period_start,
        end=period_end,
    )
    counts_by_id = {c.booth_id: c for c in counts}

    # Draft visits & last activity timestamp per booth (aggregate SQL only, never individual responses)
    scoped_ids = set(booth_map.keys())
    draft_by_booth: dict[UUID, int] = {}
    last_activity_by_booth: dict[UUID, datetime] = {}
    if scoped_ids:
        ref_period = period_filter(HouseholdReference.created_at, period_start, period_end)
        for b_id, cnt in db.execute(
            select(Assignment.booth_id, func.count(Visit.id))
            .join(Assignment, Assignment.id == Visit.assignment_id)
            .join(HouseholdReference, HouseholdReference.id == Assignment.household_reference_id)
            .where(
                Assignment.booth_id.in_(scoped_ids),
                Assignment.valid_to.is_(None),
                Assignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
                Visit.status == "draft",
                *ref_period,
            )
            .group_by(Assignment.booth_id)
        ):
            draft_by_booth[b_id] = int(cnt)

        for b_id, max_ts in db.execute(
            select(Assignment.booth_id, func.max(Visit.last_saved_at))
            .join(Assignment, Assignment.id == Visit.assignment_id)
            .where(Assignment.booth_id.in_(scoped_ids))
            .group_by(Assignment.booth_id)
        ):
            if max_ts is not None:
                last_activity_by_booth[b_id] = max_ts

    booth_items: list[BoothOperationalMapItemOut] = []
    assigned_booths = 0
    unassigned_booths = 0
    booths_in_progress = 0
    completed_booths = 0
    no_data_booths = 0

    tot_refs = 0
    tot_assigned = 0
    tot_pending = 0
    tot_declined = 0
    tot_drafts = 0
    tot_v1 = 0
    tot_elig_v2 = 0
    tot_v2 = 0

    for b in booths:
        c = counts_by_id.get(b.id)
        t_refs = c.total_references if c else 0
        u_refs = c.unassigned_references if c else 0
        a_refs = c.assigned_references if c else 0
        p_asg = c.pending_assignments if c else 0
        d_asg = c.declined_assignments if c else 0
        s_v1 = c.submitted_v1 if c else 0
        e_v2 = c.eligible_v2 if c else 0
        s_v2 = c.submitted_v2 if c else 0
        dr_v = draft_by_booth.get(b.id, 0)

        state = _compute_operational_state(
            total_references=t_refs,
            assigned_references=a_refs,
            pending_assignments=p_asg,
            submitted_v1=s_v1,
            eligible_v2=e_v2,
            submitted_v2=s_v2,
            draft_visits=dr_v,
        )
        if state == "no_operational_data":
            no_data_booths += 1
        elif state == "unassigned":
            unassigned_booths += 1
        elif state == "assigned":
            assigned_booths += 1
        elif state == "in_progress":
            assigned_booths += 1
            booths_in_progress += 1
        elif state == "completed":
            assigned_booths += 1
            completed_booths += 1

        tot_refs += t_refs
        tot_assigned += a_refs
        tot_pending += p_asg
        tot_declined += d_asg
        tot_drafts += dr_v
        tot_v1 += s_v1
        tot_elig_v2 += e_v2
        tot_v2 += s_v2

        booth_items.append(
            BoothOperationalMapItemOut(
                booth_id=b.id,
                booth_code=b.code,
                polling_station_name=b.display_name,
                booth_short=format_short_booth_address(b.code, b.display_name),
                operational_state=state,
                total_references=t_refs,
                unassigned_references=u_refs,
                assigned_references=a_refs,
                pending_assignments=p_asg,
                declined_assignments=d_asg,
                draft_visits=dr_v,
                submitted_v1=s_v1,
                eligible_v2=e_v2,
                submitted_v2=s_v2,
                visit_1_pct=_pct(s_v1, a_refs),
                visit_2_pct=_pct(s_v2, e_v2),
                overall_completion_pct=_pct(s_v2, a_refs),
                data_availability="available" if (t_refs > 0 or a_refs > 0) else "no_records",
                last_activity_at=last_activity_by_booth.get(b.id),
            )
        )

    elector_rep = get_elector_summary_report(
        db, allowed_constituency_ids={constituency.id}, constituency_id=constituency.id
    )
    if elector_rep.latest:
        el = elector_rep.latest
        elector_out = ConstituencyElectorAggregateOut(
            available=True,
            geographic_level="constituency",
            roll_year=el.roll_year,
            roll_type=el.roll_type,
            publication_date=el.publication_date,
            total_electors=el.total_electors,
            male_electors=el.male_electors,
            female_electors=el.female_electors,
            third_gender_electors=el.third_gender_electors,
            publisher=el.publisher,
            source_url=el.source_url,
            verification_status=el.verification_status,
            note="Constituency-level official roll aggregate only. Never artificially distributed across polling stations.",
        )
    else:
        elector_out = ConstituencyElectorAggregateOut(
            available=False,
            geographic_level="constituency",
            note="No verified constituency elector summary is currently stored for this constituency.",
        )

    return ConstituencyOperationalMapOut(
        constituency_id=constituency.id,
        constituency_code=constituency.code,
        constituency_name=constituency.name,
        generated_at=now,
        period_start=period_start.isoformat() if period_start else None,
        period_end=period_end.isoformat() if period_end else None,
        total_booths=len(booths),
        assigned_booths=assigned_booths,
        unassigned_booths=unassigned_booths,
        booths_in_progress=booths_in_progress,
        completed_booths=completed_booths,
        no_data_booths=no_data_booths,
        total_references=tot_refs,
        assigned_references=tot_assigned,
        pending_assignments=tot_pending,
        declined_assignments=tot_declined,
        draft_visits=tot_drafts,
        submitted_v1=tot_v1,
        eligible_v2=tot_elig_v2,
        submitted_v2=tot_v2,
        visit_1_completion_pct=_pct(tot_v1, tot_assigned),
        visit_2_completion_pct=_pct(tot_v2, tot_elig_v2),
        overall_completion_pct=_pct(tot_v2, tot_assigned),
        elector_summary=elector_out,
        booths=booth_items,
    )


def get_geographic_quality(
    db: Session,
    *,
    constituency: Constituency,
    scoped_booth_ids: set[UUID],
) -> GeographicQualityOut:
    now = datetime.now(UTC)
    geom_out = get_constituency_geometry(db, constituency)
    booths_out = get_constituency_booths_geospatial(
        db, constituency=constituency, scoped_booth_ids=scoped_booth_ids
    )
    postgis_avail = _check_postgis_available(db)

    verified_pts: list[tuple[str, float, float]] = []
    outside_booths: list[str] = []
    missing_source_booths: list[str] = []
    missing_location_codes: list[str] = []
    latest_ts: datetime | None = geom_out.updated_at

    for b in booths_out.booths:
        if b.updated_at and (latest_ts is None or b.updated_at > latest_ts):
            latest_ts = b.updated_at
        if not b.booth_source_reference:
            missing_source_booths.append(b.booth_code)
        if b.coordinate_status == "verified" and b.longitude is not None and b.latitude is not None:
            verified_pts.append((b.booth_code, b.longitude, b.latitude))
            if b.within_constituency_boundary is False:
                outside_booths.append(b.booth_code)
        else:
            missing_location_codes.append(b.booth_code)

    dup_groups = [
        DuplicateCoordinateGroupOut(**g) for g in detect_duplicate_coordinate_groups(verified_pts)
    ]

    limitations: list[str] = []
    if geom_out.verification_status != "verified":
        limitations.append(
            f"Constituency boundary is '{geom_out.verification_status}' (DataMeet India_AC.shp WGS84); awaiting official ECI/CEO Goa digital shapefile."
        )
    if booths_out.verified_count < booths_out.total_booths:
        limitations.append(
            f"{booths_out.total_booths - booths_out.verified_count} of {booths_out.total_booths} polling stations lack verified GPS coordinates; missing markers are never fabricated."
        )
    limitations.append(
        "Official booth-area polygons are unavailable; artificial Voronoi polygons and booth-level choropleths are intentionally disabled."
    )
    limitations.append(
        "Historical 2012/2017 Form 20 records reflect a 46-booth delimitation and are never mapped onto the current 48-booth registry."
    )
    if not postgis_avail:
        limitations.append(
            "Local postgres:17-alpine container does not bundle PostGIS; WGS84 SRID-4326 coordinates and GeoJSON geometries are stored in PostgreSQL JSONB + Float columns with range constraints."
        )

    return GeographicQualityOut(
        constituency_id=constituency.id,
        constituency_code=constituency.code,
        constituency_name=constituency.name,
        generated_at=now,
        postgis_available=postgis_avail,
        storage_mode="postgis_srid4326" if postgis_avail else "wgs84_srid4326_jsonb",
        boundary_verification_status=geom_out.verification_status,
        boundary_source=geom_out.source,
        boundary_valid=geom_out.geometry_valid,
        boundary_issues=geom_out.validation_issues,
        total_booths=booths_out.total_booths,
        verified_coordinates=booths_out.verified_count,
        candidate_coordinates=booths_out.candidate_count,
        unavailable_coordinates=booths_out.unavailable_count,
        rejected_coordinates=booths_out.rejected_count,
        coordinate_completeness_pct=_pct(booths_out.verified_count, booths_out.total_booths),
        duplicate_coordinate_groups=dup_groups,
        outside_boundary_booths=outside_booths,
        missing_source_metadata_booths=missing_source_booths,
        missing_location_booth_codes=missing_location_codes,
        source_freshness_at=latest_ts,
        limitations=limitations,
    )


def get_constituency_cadre_geospatial(
    db: Session,
    *,
    constituency: Constituency,
    scoped_booth_ids: set[UUID],
) -> ConstituencyCadreGeospatialOut:
    """Party cadres aggregated by their mapped polling booth for geospatial display.

    Cadre records carry no individual coordinates, so each booth's cadres are placed at
    that booth's verified polling-station coordinate. Booths without verified coordinates
    remain represented in the aggregate (unmapped) without fabricated map points.
    """
    now = datetime.now(UTC)
    if not scoped_booth_ids:
        return ConstituencyCadreGeospatialOut(
            constituency_id=constituency.id,
            constituency_code=constituency.code,
            constituency_name=constituency.name,
            generated_at=now,
            total_cadres=0,
            booths_with_cadres=0,
            mapped_booths=0,
            unmapped_booths=0,
            villages=[],
            booths=[],
        )

    booths = list(
        db.scalars(
            select(Booth)
            .where(
                Booth.constituency_id == constituency.id,
                Booth.id.in_(scoped_booth_ids),
            )
            .order_by(Booth.code)
        )
    )
    booth_ids = [b.id for b in booths]
    if not booth_ids:
        cadres: list[CadreMember] = []
    else:
        cadres = list(
            db.scalars(
                select(CadreMember)
                .where(
                    CadreMember.constituency_id == constituency.id,
                    CadreMember.booth_id.in_(booth_ids),
                )
                .order_by(
                    CadreMember.booth_number.asc(),
                    CadreMember.serial_number.asc(),
                    CadreMember.full_name.asc(),
                )
            )
        )
    meta_rows = (
        list(
            db.scalars(
                select(BoothGeospatialMetadata).where(
                    BoothGeospatialMetadata.booth_id.in_(booth_ids)
                )
            )
        )
        if booth_ids
        else []
    )
    meta_by_booth = {m.booth_id: m for m in meta_rows}

    cadres_by_booth: dict[UUID, list[CadreMember]] = {}
    for cm in cadres:
        cadres_by_booth.setdefault(cm.booth_id, []).append(cm)

    booth_items: list[BoothCadreGeospatialOut] = []
    all_villages: set[str] = set()
    mapped_booths = 0
    for b in booths:
        members = cadres_by_booth.get(b.id)
        if not members:
            continue
        meta = meta_by_booth.get(b.id)
        is_verified = bool(
            meta is not None
            and meta.verification_status == "verified"
            and meta.longitude is not None
            and meta.latitude is not None
        )
        lon = round(meta.longitude, 6) if is_verified and meta.longitude is not None else None
        lat = round(meta.latitude, 6) if is_verified and meta.latitude is not None else None
        if lon is not None and lat is not None:
            mapped_booths += 1
        villages = sorted({cm.village for cm in members})
        all_villages.update(villages)
        booth_items.append(
            BoothCadreGeospatialOut(
                booth_id=b.id,
                booth_code=b.code,
                booth_number=members[0].booth_number,
                polling_station_name=b.display_name,
                booth_short=format_short_booth_address(b.code, b.display_name),
                longitude=lon,
                latitude=lat,
                coordinate_status=(
                    meta.verification_status  # type: ignore[arg-type]
                    if meta is not None
                    else "unavailable"
                ),
                within_constituency_boundary=(
                    meta.within_constituency_boundary if meta is not None else None
                ),
                cadre_count=len(members),
                villages=villages,
                cadres=[
                    CadreGeospatialMemberOut(
                        id=cm.id,
                        serial_number=cm.serial_number,
                        full_name=format_voter_name(cm.full_name) or cm.full_name,
                        village=cm.village,
                        phone_number=cm.phone_number,
                        source_reference=cm.source_reference,
                        updated_at=cm.updated_at,
                    )
                    for cm in members
                ],
            )
        )

    return ConstituencyCadreGeospatialOut(
        constituency_id=constituency.id,
        constituency_code=constituency.code,
        constituency_name=constituency.name,
        generated_at=now,
        total_cadres=len(cadres),
        booths_with_cadres=len(booth_items),
        mapped_booths=mapped_booths,
        unmapped_booths=len(booth_items) - mapped_booths,
        villages=sorted(all_villages),
        booths=booth_items,
    )


def get_constituency_layers(
    db: Session,
    *,
    constituency: Constituency,
    scoped_booth_ids: set[UUID],
    include_cadre_layer: bool = False,
) -> ConstituencyLayersOut:
    now = datetime.now(UTC)
    geom_out = get_constituency_geometry(db, constituency)
    booths_out = get_constituency_booths_geospatial(
        db, constituency=constituency, scoped_booth_ids=scoped_booth_ids
    )
    op_out = get_constituency_operational_map(
        db, constituency=constituency, scoped_booth_ids=scoped_booth_ids
    )

    has_verified_pins = booths_out.verified_count > 0
    no_pins_reason = (
        None
        if has_verified_pins
        else f"0 of {booths_out.total_booths} booths have verified coordinates. Use Admin Coordinate Verification to verify polling-station locations."
    )

    cadre_layer: MapLayerConfigOut | None = None
    if include_cadre_layer:
        cadre_booth_count = 0
        if scoped_booth_ids:
            row = db.execute(
                select(
                    func.count(func.distinct(CadreMember.booth_id)),
                ).where(
                    CadreMember.constituency_id == constituency.id,
                    CadreMember.booth_id.in_(scoped_booth_ids),
                )
            ).one()
            cadre_booth_count = int(row[0] or 0)
        cadre_unavailable_reason = (
            no_pins_reason
            if not has_verified_pins
            else (
                "No party cadre members are mapped to polling booths in this constituency."
                if cadre_booth_count == 0
                else None
            )
        )
        cadre_layer = MapLayerConfigOut(
            layer_id="cadre_locations",
            code="G",
            title="Party Cadre Locations",
            description=(
                "Party cadre members grouped by their mapped polling booth and plotted at the "
                "booth's verified coordinate. Count badges open the booth cadre roster."
            ),
            geographic_level="booth",
            default_visible=True,
            available=has_verified_pins and cadre_booth_count > 0,
            feature_count=cadre_booth_count,
            attributes=["booth_code", "cadre_count", "villages", "cadre_members"],
            unavailable_reason=cadre_unavailable_reason,
            legend=[
                MapLayerLegendItemOut(label="Cadre Count Badge (1+)", color="#7C3AED"),
                MapLayerLegendItemOut(label="Cadre Density (5+ / 15+)", color="#4C1D95"),
            ],
        )

    layers = [
        MapLayerConfigOut(
            layer_id="constituency_boundary",
            code="A",
            title="Constituency Boundary",
            description=f"Authoritative {constituency.code} polygon ({geom_out.verification_status}).",
            geographic_level="constituency",
            default_visible=True,
            available=geom_out.geometry is not None and geom_out.geometry_valid,
            feature_count=1 if geom_out.geometry is not None else 0,
            attributes=["constituency_code", "verification_status", "bbox", "source"],
            unavailable_reason=None
            if geom_out.geometry
            else "Constituency boundary geometry is not loaded in PostgreSQL.",
            legend=[
                MapLayerLegendItemOut(
                    label=f"Boundary ({geom_out.verification_status})",
                    color="#0B1F49",
                    shape="polygon",
                ),
                MapLayerLegendItemOut(label="Active Accent", color="#D4B875", shape="dashed"),
            ],
        ),
        MapLayerConfigOut(
            layer_id="polling_station_markers",
            code="B",
            title="Polling-Station Markers",
            description="Interactive point markers for verified polling-station coordinates only.",
            geographic_level="booth",
            default_visible=True,
            available=has_verified_pins,
            feature_count=booths_out.verified_count,
            attributes=[
                "booth_code",
                "polling_station_name",
                "coordinate_status",
                "source_reference",
            ],
            unavailable_reason=no_pins_reason,
            legend=[
                MapLayerLegendItemOut(label="Verified Polling Station", color="#0B1F49"),
                MapLayerLegendItemOut(
                    label="Admin Candidate Preview", color="#D97706", shape="ring"
                ),
            ],
        ),
        MapLayerConfigOut(
            layer_id="operational_coverage",
            code="C",
            title="Operational Coverage",
            description="Booth assignment & submission state backed by PostgreSQL operational queries.",
            geographic_level="booth",
            default_visible=True,
            available=has_verified_pins,
            feature_count=booths_out.verified_count,
            attributes=[
                "operational_state",
                "assigned_references",
                "pending_assignments",
                "submitted_v1",
                "submitted_v2",
            ],
            unavailable_reason=no_pins_reason,
            legend=[
                MapLayerLegendItemOut(label="Completed", color="#059669"),
                MapLayerLegendItemOut(label="Work in Progress", color="#2563EB"),
                MapLayerLegendItemOut(label="Assigned (Pending)", color="#D97706"),
                MapLayerLegendItemOut(label="Unassigned / No Data", color="#64748B"),
            ],
        ),
        MapLayerConfigOut(
            layer_id="visit_progression",
            code="D",
            title="Visit Progression (V1 / V2)",
            description="Toggle between Visit 1 progress, Visit 2 progress, and overall workflow completion.",
            geographic_level="booth",
            default_visible=False,
            available=has_verified_pins,
            feature_count=booths_out.verified_count,
            attributes=["visit_1_pct", "visit_2_pct", "overall_completion_pct", "draft_visits"],
            unavailable_reason=no_pins_reason,
            legend=[
                MapLayerLegendItemOut(label=">= 75% Complete", color="#059669"),
                MapLayerLegendItemOut(label="25%–74% Complete", color="#2563EB"),
                MapLayerLegendItemOut(label="1%–24% Complete", color="#D97706"),
                MapLayerLegendItemOut(label="0% / No Denominator", color="#94A3B8"),
            ],
        ),
        MapLayerConfigOut(
            layer_id="elector_aggregates",
            code="E",
            title="Elector Aggregates (Constituency)",
            description="Official constituency-level elector aggregate (never distributed across booths).",
            geographic_level="constituency",
            default_visible=True,
            available=op_out.elector_summary.available,
            feature_count=1 if op_out.elector_summary.available else 0,
            attributes=[
                "total_electors",
                "male_electors",
                "female_electors",
                "third_gender_electors",
                "roll_year",
            ],
            unavailable_reason=None
            if op_out.elector_summary.available
            else "No verified constituency elector summary is stored.",
            legend=[
                MapLayerLegendItemOut(
                    label="Constituency Aggregate Only", color="#1E3A8A", shape="polygon"
                ),
            ],
        ),
        MapLayerConfigOut(
            layer_id="data_quality",
            code="F",
            title="Geographic Data Quality",
            description="Highlights coordinate verification status, boundary containment, and candidate previews.",
            geographic_level="booth",
            default_visible=True,
            available=True,
            feature_count=booths_out.verified_count + booths_out.candidate_count,
            attributes=[
                "coordinate_status",
                "within_constituency_boundary",
                "boundary_verification_status",
            ],
            unavailable_reason=None,
            legend=[
                MapLayerLegendItemOut(label="Verified Inside Boundary", color="#059669"),
                MapLayerLegendItemOut(
                    label="Candidate Pending Review", color="#D97706", shape="ring"
                ),
                MapLayerLegendItemOut(label="Outside Boundary Warning", color="#DC2626"),
                MapLayerLegendItemOut(
                    label="Provisional Boundary", color="#B45309", shape="dashed"
                ),
            ],
        ),
    ]
    if cadre_layer is not None:
        layers.append(cadre_layer)

    return ConstituencyLayersOut(
        constituency_id=constituency.id,
        constituency_code=constituency.code,
        constituency_name=constituency.name,
        generated_at=now,
        layers=layers,
    )


def _get_or_create_booth_geo(db: Session, booth: Booth) -> BoothGeospatialMetadata:
    meta = db.scalar(
        select(BoothGeospatialMetadata).where(BoothGeospatialMetadata.booth_id == booth.id)
    )
    if meta is None:
        meta = BoothGeospatialMetadata(
            booth_id=booth.id,
            geometry_type="Point",
            srid=4326,
            verification_status="unavailable",
        )
        db.add(meta)
        db.flush()
    return meta


def submit_booth_candidate_coordinate(
    db: Session,
    *,
    booth: Booth,
    constituency_code: str,
    payload: BoothCandidateCoordinateIn,
    actor_user_id: UUID,
    request_id: str | None,
) -> BoothGeospatialOut:
    meta = _get_or_create_booth_geo(db, booth)
    const_geo = db.scalar(
        select(ConstituencyGeospatialMetadata).where(
            ConstituencyGeospatialMetadata.constituency_id == booth.constituency_id
        )
    )
    boundary_geom = const_geo.geometry_json if const_geo else None
    within = (
        point_in_geojson_geometry(payload.longitude, payload.latitude, boundary_geom)
        if boundary_geom
        else None
    )

    now = datetime.now(UTC)
    meta.candidate_longitude = round(payload.longitude, 6)
    meta.candidate_latitude = round(payload.latitude, 6)
    meta.candidate_source = payload.coordinate_source.strip()
    meta.candidate_source_reference = payload.source_reference.strip()
    meta.candidate_submitted_by = actor_user_id
    meta.candidate_submitted_at = now
    if payload.review_notes is not None:
        meta.review_notes = payload.review_notes.strip() or None
    # Keep existing verified status if already verified; otherwise mark as candidate awaiting review
    if meta.verification_status != "verified":
        meta.verification_status = "candidate"
        meta.within_constituency_boundary = within

    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="geospatial.booth_coordinate_candidate_submitted",
        target_type="booth",
        target_id=booth.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(meta)
    user_ids = {u for u in (meta.verified_by_user_id, meta.candidate_submitted_by) if u}
    return _serialize_booth_geospatial(
        booth, constituency_code, meta, _user_names_map(db, user_ids), boundary_geom
    )


def verify_booth_coordinate(
    db: Session,
    *,
    booth: Booth,
    constituency_code: str,
    payload: BoothVerifyCoordinateIn,
    actor_user_id: UUID,
    request_id: str | None,
) -> BoothGeospatialOut:
    meta = _get_or_create_booth_geo(db, booth)
    lon = payload.longitude if payload.longitude is not None else meta.candidate_longitude
    lat = payload.latitude if payload.latitude is not None else meta.candidate_latitude
    src = payload.coordinate_source.strip() if payload.coordinate_source else meta.candidate_source
    src_ref = (
        payload.source_reference.strip()
        if payload.source_reference
        else meta.candidate_source_reference
    )
    if lon is None or lat is None:
        raise AppError(
            422,
            "MISSING_COORDINATES",
            "Cannot verify booth location without candidate or provided longitude and latitude.",
        )
    if not src or not src_ref:
        raise AppError(
            422,
            "MISSING_PROVENANCE",
            "Coordinate source and source reference are required to verify a polling-station location.",
        )

    const_geo = db.scalar(
        select(ConstituencyGeospatialMetadata).where(
            ConstituencyGeospatialMetadata.constituency_id == booth.constituency_id
        )
    )
    boundary_geom = const_geo.geometry_json if const_geo else None
    within = point_in_geojson_geometry(lon, lat, boundary_geom) if boundary_geom else None

    now = datetime.now(UTC)
    meta.longitude = round(lon, 6)
    meta.latitude = round(lat, 6)
    meta.geometry_json = make_point_geojson(meta.longitude, meta.latitude)
    meta.coordinate_source = src
    meta.source_reference = src_ref
    meta.verification_status = "verified"
    meta.within_constituency_boundary = within
    meta.verified_by_user_id = actor_user_id
    meta.verified_at = now
    if payload.review_notes is not None:
        meta.review_notes = payload.review_notes.strip() or None

    # Clear staged candidate once promoted
    meta.candidate_longitude = None
    meta.candidate_latitude = None
    meta.candidate_source = None
    meta.candidate_source_reference = None
    meta.candidate_submitted_by = None
    meta.candidate_submitted_at = None

    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="geospatial.booth_coordinate_verified",
        target_type="booth",
        target_id=booth.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(meta)
    user_ids = {u for u in (meta.verified_by_user_id, meta.candidate_submitted_by) if u}
    return _serialize_booth_geospatial(
        booth, constituency_code, meta, _user_names_map(db, user_ids), boundary_geom
    )


def reject_booth_coordinate(
    db: Session,
    *,
    booth: Booth,
    constituency_code: str,
    payload: BoothRejectCoordinateIn,
    actor_user_id: UUID,
    request_id: str | None,
) -> BoothGeospatialOut:
    meta = _get_or_create_booth_geo(db, booth)
    const_geo = db.scalar(
        select(ConstituencyGeospatialMetadata).where(
            ConstituencyGeospatialMetadata.constituency_id == booth.constituency_id
        )
    )
    boundary_geom = const_geo.geometry_json if const_geo else None
    now = datetime.now(UTC)

    meta.longitude = None
    meta.latitude = None
    meta.geometry_json = None
    meta.coordinate_source = None
    meta.source_reference = None
    meta.candidate_longitude = None
    meta.candidate_latitude = None
    meta.candidate_source = None
    meta.candidate_source_reference = None
    meta.candidate_submitted_by = None
    meta.candidate_submitted_at = None
    meta.within_constituency_boundary = None
    meta.verification_status = "unavailable" if payload.reset_to_unavailable else "rejected"
    meta.review_notes = payload.review_notes.strip()
    meta.verified_by_user_id = actor_user_id
    meta.verified_at = now

    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="geospatial.booth_coordinate_rejected",
        target_type="booth",
        target_id=booth.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(meta)
    user_ids = {u for u in (meta.verified_by_user_id, meta.candidate_submitted_by) if u}
    return _serialize_booth_geospatial(
        booth, constituency_code, meta, _user_names_map(db, user_ids), boundary_geom
    )
