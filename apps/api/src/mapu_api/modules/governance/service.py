"""Governance services: dataset provenance/health and access/audit posture.

Everything is computed from PostgreSQL. Counts that are zero are reported as ``no_records``
with a reason; they are never presented as verified data.
"""

import re
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.modules.assignments.models import Assignment, HouseholdReference
from mapu_api.modules.governance.schemas import (
    AccessHealth,
    AuditHealth,
    DatasetProvenance,
    DatasetStatus,
    DataSourceStatusResponse,
    GovernanceSummaryResponse,
    PolicyStatus,
)
from mapu_api.modules.identity.models import UserMfa, UserSession
from mapu_api.modules.intelligence.domain.suppression import DEFAULT_POLICY
from mapu_api.modules.organisation.models import (
    AuditEvent,
    Booth,
    BoothElectionResult,
    ConstituencyElectorSummary,
    ElectionEvent,
    User,
    UserRole,
)
from mapu_api.modules.surveys.models import Response, Visit

_SHA = re.compile(r"sha256:([0-9a-f]{64})")
_URL = re.compile(r"https?://[^\s)]+")


def _age_days(ts: datetime | None, now: datetime) -> int | None:
    if ts is None:
        return None
    return max(0, (now - ts).days)


def get_data_source_status(
    db: Session, *, allowed_constituency_ids: set[UUID]
) -> DataSourceStatusResponse:
    now = datetime.now(UTC)
    ids = allowed_constituency_ids
    datasets: list[DatasetStatus] = []

    # 1. Booth / polling-station registry
    booth_rows = (
        list(
            db.execute(
                select(Booth.source_reference, Booth.updated_at).where(
                    Booth.constituency_id.in_(ids)
                )
            )
        )
        if ids
        else []
    )
    booth_count = len(booth_rows)
    unreferenced = sum(1 for r in booth_rows if not r[0])
    urls = sorted({m for r in booth_rows if r[0] for m in _URL.findall(r[0])})
    shas = sorted({m for r in booth_rows if r[0] for m in _SHA.findall(r[0])})
    last = max((r[1] for r in booth_rows), default=None)
    warnings: list[str] = []
    if unreferenced:
        warnings.append(f"{unreferenced} booth record(s) carry no source reference.")
    if booth_count:
        warnings.append(
            "No verified polling-station coordinates or location descriptions are stored."
        )
    datasets.append(
        DatasetStatus(
            dataset_id="booth_registry",
            name="Polling-station (booth) registry",
            geographic_level="booth",
            table="booths",
            record_count=booth_count,
            status="no_records"
            if booth_count == 0
            else ("partial" if unreferenced else "available"),
            verification_status="source_referenced"
            if booth_count and not unreferenced
            else "provisional",
            last_updated_at=last,
            age_days=_age_days(last, now),
            provenance=DatasetProvenance(
                source_urls=urls,
                source_sha256=shas,
                authority="Chief Electoral Officer, Goa"
                if any("ceo.goa.gov.in" in u for u in urls)
                else None,
            ),
            warnings=warnings,
        )
    )

    # 2. Aggregate elector summaries
    es = (
        list(
            db.scalars(
                select(ConstituencyElectorSummary)
                .where(ConstituencyElectorSummary.constituency_id.in_(ids))
                .order_by(ConstituencyElectorSummary.roll_year.desc())
            )
        )
        if ids
        else []
    )
    es_warn: list[str] = []
    if any(s.roll_type == "draft" for s in es):
        es_warn.append("Latest snapshot is a draft roll; it is not a final roll.")
    if any(s.verification_status != "verified" for s in es):
        es_warn.append("One or more snapshots are not marked verified.")
    es_warn.append(
        "Aggregates exist at constituency level only; booth-level aggregates unavailable."
    )
    datasets.append(
        DatasetStatus(
            dataset_id="constituency_elector_summaries",
            name="Aggregate elector summaries",
            geographic_level="constituency",
            table="constituency_elector_summaries",
            record_count=len(es),
            status="no_records" if not es else "available",
            verification_status="verified"
            if es and all(s.verification_status == "verified" for s in es)
            else "provisional",
            last_updated_at=max((s.retrieval_date for s in es), default=None),
            age_days=_age_days(max((s.retrieval_date for s in es), default=None), now),
            provenance=DatasetProvenance(
                source_urls=sorted({s.source_url for s in es}),
                source_sha256=sorted({s.source_sha256 for s in es}),
                authority=es[0].publisher if es else None,
                revision=", ".join(sorted({f"{s.roll_type} {s.roll_year}" for s in es})) or None,
            ),
            warnings=es_warn if es else ["No aggregate elector summary has been imported."],
        )
    )

    # 3. Historical election events (constituency-level)
    events = (
        list(db.scalars(select(ElectionEvent).where(ElectionEvent.constituency_id.in_(ids))))
        if ids
        else []
    )
    ev_warn = [
        f"{e.election_year}: votes polled unavailable (source extraction blocked)."
        for e in events
        if e.total_votes_polled is None
    ]
    datasets.append(
        DatasetStatus(
            dataset_id="election_events",
            name="Historical election events (constituency totals)",
            geographic_level="constituency",
            table="election_events",
            record_count=len(events),
            status="no_records" if not events else ("partial" if ev_warn else "available"),
            verification_status="verified" if events else "not_applicable",
            last_updated_at=max((e.created_at for e in events), default=None),
            age_days=_age_days(max((e.created_at for e in events), default=None), now),
            provenance=DatasetProvenance(
                source_urls=sorted({e.source_reference for e in events}),
                source_sha256=sorted({e.source_sha256 for e in events if e.source_sha256}),
                authority="Chief Electoral Officer, Goa" if events else None,
                revision=", ".join(
                    str(e.election_year) for e in sorted(events, key=lambda x: x.election_year)
                )
                or None,
            ),
            warnings=ev_warn,
        )
    )

    # 4. Booth-level historical results
    br = int(db.scalar(select(func.count()).select_from(BoothElectionResult)) or 0)
    datasets.append(
        DatasetStatus(
            dataset_id="booth_election_results",
            name="Historical booth-level results",
            geographic_level="booth",
            table="booth_election_results",
            record_count=br,
            status="no_records" if br == 0 else "available",
            verification_status="not_applicable",
            warnings=[
                (
                    "2012/2017 Form 20 used 46-booth numbering; no officially verified mapping to "
                    "the current 48-booth registry exists."
                ),
                "2022 Form 20 is a scanned image; machine-readable extraction is blocked.",
            ]
            if br == 0
            else [],
        )
    )

    # 5. Operational survey records (workflow data only)
    refs = int(db.scalar(select(func.count()).select_from(HouseholdReference)) or 0)
    asg = int(db.scalar(select(func.count()).select_from(Assignment)) or 0)
    vis = int(db.scalar(select(func.count()).select_from(Visit)) or 0)
    res = int(db.scalar(select(func.count()).select_from(Response)) or 0)
    datasets.append(
        DatasetStatus(
            dataset_id="operational_records",
            name="Operational workflow records (references, assignments, visits, responses)",
            geographic_level="booth",
            table="household_references,assignments,visits,responses",
            record_count=refs + asg + vis + res,
            status="no_records" if (refs + asg + vis + res) == 0 else "available",
            verification_status="not_applicable",
            warnings=["No fieldwork has been recorded; completion rates cannot be calculated."]
            if (refs + asg + vis + res) == 0
            else [],
        )
    )

    return DataSourceStatusResponse(
        generated_at=now,
        datasets=datasets,
        warning_count=sum(len(d.warnings) for d in datasets),
    )


def get_governance_summary(
    db: Session, *, allowed_constituency_ids: set[UUID]
) -> GovernanceSummaryResponse:
    now = datetime.now(UTC)

    status_counts = dict(db.execute(select(User.status, func.count()).group_by(User.status)).all())
    role_counts = dict(
        db.execute(
            select(UserRole.role_code, func.count())
            .where(UserRole.revoked_at.is_(None))
            .group_by(UserRole.role_code)
        ).all()
    )
    mfa = int(
        db.scalar(select(func.count()).select_from(UserMfa).where(UserMfa.is_enabled.is_(True)))
        or 0
    )
    sessions = int(
        db.scalar(
            select(func.count())
            .select_from(UserSession)
            .where(UserSession.revoked_at.is_(None), UserSession.expires_at > now)
        )
        or 0
    )
    with_role = select(UserRole.user_id).where(UserRole.revoked_at.is_(None))
    without_role = int(
        db.scalar(select(func.count()).select_from(User).where(User.id.not_in(with_role))) or 0
    )
    access = AccessHealth(
        users_total=sum(status_counts.values()),
        users_active=int(status_counts.get("active", 0)),
        users_deactivated=int(status_counts.get("deactivated", 0)),
        users_pending=int(status_counts.get("pending", 0)),
        mfa_enabled_users=mfa,
        active_sessions=sessions,
        role_assignments={k: int(v) for k, v in role_counts.items()},
        users_without_active_role=without_role,
    )

    day = now - timedelta(hours=24)
    week = now - timedelta(days=7)
    top = db.execute(
        select(AuditEvent.action, func.count())
        .where(AuditEvent.occurred_at >= week)
        .group_by(AuditEvent.action)
        .order_by(func.count().desc(), AuditEvent.action)
        .limit(8)
    ).all()
    audit = AuditHealth(
        events_total=int(db.scalar(select(func.count()).select_from(AuditEvent)) or 0),
        events_last_24h=int(
            db.scalar(
                select(func.count()).select_from(AuditEvent).where(AuditEvent.occurred_at >= day)
            )
            or 0
        ),
        non_success_events_last_24h=int(
            db.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.occurred_at >= day, AuditEvent.outcome != "success")
            )
            or 0
        ),
        top_actions_last_7d={a: int(n) for a, n in top},
    )

    policies = [
        PolicyStatus(
            policy="Small-cell suppression threshold",
            version=DEFAULT_POLICY.policy_version,
            value=f"N={DEFAULT_POLICY.min_cell_size}",
            status=DEFAULT_POLICY.policy_status,
            approved=False,
            note="Provisional. Remains pending formal Privacy Owner approval.",
        )
    ]
    sources = get_data_source_status(db, allowed_constituency_ids=allowed_constituency_ids)
    open_items = ["Privacy Owner approval of the N=10 suppression threshold is outstanding."]
    if mfa < access.users_active:
        open_items.append(f"{access.users_active - mfa} active account(s) have no MFA enrolment.")
    open_items.extend(
        w for d in sources.datasets for w in d.warnings if d.status in ("partial", "no_records")
    )
    return GovernanceSummaryResponse(
        generated_at=now,
        access=access,
        audit=audit,
        policies=policies,
        dataset_warning_count=sources.warning_count,
        open_items=open_items,
    )
