"""Deterministic Intelligence Engine services (field ops, issues, insights, historical port)."""

from datetime import UTC, date, datetime
from typing import Protocol
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.modules.intelligence.domain.insights import (
    derive_issue_insights,
    derive_operational_insights,
)
from mapu_api.modules.intelligence.domain.metrics import (
    METRIC_BOOTH_ACTIVE_COVERAGE,
    METRIC_COMPLETED_SUBMISSIONS,
    METRIC_DECLINED_CONSENT_SHARE,
    METRIC_DEFINITIONS,
    METRIC_PENDING_ASSIGNMENTS,
    METRIC_REFERENCES_ASSIGNED_SHARE,
    METRIC_UNASSIGNED_REFERENCES,
    METRIC_VISIT_1_PROGRESS,
    METRIC_VISIT_2_PROGRESS,
)
from mapu_api.modules.intelligence.domain.suppression import (
    DEFAULT_POLICY,
    SuppressionPolicy,
    apply_partition_suppression,
    check_differencing_risk,
    suppress_count,
)
from mapu_api.modules.intelligence.repositories.aggregate_queries import (
    BoothOperationalCounts,
    QuestionAggregateCounts,
    query_booth_operational_counts,
    query_community_issue_counts,
)
from mapu_api.modules.intelligence.schemas import (
    BoothCoverage,
    CommunityIssuesResponse,
    ElectorSummaryItem,
    ElectorSummaryResponse,
    HistoricalContextResponse,
    HistoricalEventSummary,
    InsightOut,
    InsightsResponse,
    IssueCategoryCount,
    MetricValue,
    OperationalCoverageResponse,
    QuestionIssueDistribution,
    SuppressionMetadata,
)
from mapu_api.modules.organisation.models import (
    Booth,
    BoothElectionResult,
    Constituency,
    ConstituencyElectorSummary,
    ElectionEvent,
)


class HistoricalContextPort(Protocol):
    """Port for integrating verified public aggregate election context in future phases."""

    def get_context(
        self,
        db: Session,
        *,
        constituency_id: UUID | None,
        booth_id: UUID | None,
        allowed_constituency_ids: set[UUID],
    ) -> HistoricalContextResponse: ...


def _make_metric(
    metric_id: str,
    numerator: int,
    denominator: int,
    *,
    start: date | None,
    end: date | None,
    calculated_at: datetime,
    policy: SuppressionPolicy | None = None,
    force_differencing_risk: bool = False,
) -> MetricValue:
    defn = METRIC_DEFINITIONS[metric_id]
    if policy is None:
        ratio = round(numerator / denominator, 4) if denominator > 0 else None
        return MetricValue(
            metric_id=metric_id,
            numerator=numerator,
            denominator=denominator,
            ratio=ratio,
            definition=defn.definition,
            period_start=start,
            period_end=end,
            calculated_at=calculated_at,
            suppressed=False,
            suppression_reason=None,
        )

    if force_differencing_risk and (numerator > 0 or denominator > 0):
        return MetricValue(
            metric_id=metric_id,
            numerator=None,
            denominator=None,
            ratio=None,
            definition=defn.definition,
            period_start=start,
            period_end=end,
            calculated_at=calculated_at,
            suppressed=True,
            suppression_reason="differencing_risk",
        )

    sup_num, num_sup, num_reason = suppress_count(numerator, policy=policy)
    sup_den, den_sup, den_reason = suppress_count(denominator, policy=policy)
    # Complementary protection on binary proportion: if denominator is visible and
    # numerator is >= min_cell_size, ensure (denominator - numerator) isn't small non-zero.
    complement_small = (
        not num_sup
        and not den_sup
        and denominator > 0
        and 0 < (denominator - numerator) < policy.min_cell_size
    )
    if num_sup or den_sup or complement_small:
        return MetricValue(
            metric_id=metric_id,
            numerator=None if (num_sup or complement_small) else sup_num,
            denominator=None if den_sup else sup_den,
            ratio=None,
            definition=defn.definition,
            period_start=start,
            period_end=end,
            calculated_at=calculated_at,
            suppressed=True,
            suppression_reason=num_reason or den_reason or "complementary_suppression",
        )

    ratio = round(numerator / denominator, 4) if denominator > 0 else None
    return MetricValue(
        metric_id=metric_id,
        numerator=numerator,
        denominator=denominator,
        ratio=ratio,
        definition=defn.definition,
        period_start=start,
        period_end=end,
        calculated_at=calculated_at,
        suppressed=False,
        suppression_reason=None,
    )


def _booth_counts_to_metrics(
    row: BoothOperationalCounts,
    *,
    start: date | None,
    end: date | None,
    calculated_at: datetime,
    policy: SuppressionPolicy | None = None,
    force_differencing_risk: bool = False,
) -> list[MetricValue]:
    return [
        _make_metric(
            METRIC_REFERENCES_ASSIGNED_SHARE,
            row.assigned_references,
            row.total_references,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=force_differencing_risk,
        ),
        _make_metric(
            METRIC_UNASSIGNED_REFERENCES,
            row.unassigned_references,
            row.total_references,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=force_differencing_risk,
        ),
        _make_metric(
            METRIC_VISIT_1_PROGRESS,
            row.submitted_v1,
            row.assigned_references,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=force_differencing_risk,
        ),
        _make_metric(
            METRIC_VISIT_2_PROGRESS,
            row.submitted_v2,
            row.eligible_v2,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=force_differencing_risk,
        ),
        _make_metric(
            METRIC_PENDING_ASSIGNMENTS,
            row.pending_assignments,
            row.assigned_references,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=force_differencing_risk,
        ),
        _make_metric(
            METRIC_DECLINED_CONSENT_SHARE,
            row.declined_assignments,
            row.assigned_references,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=force_differencing_risk,
        ),
        _make_metric(
            METRIC_COMPLETED_SUBMISSIONS,
            row.submitted_v1 + row.submitted_v2,
            row.assigned_references,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=force_differencing_risk,
        ),
    ]


def build_operational_coverage(
    db: Session,
    *,
    booth_ids: set[UUID],
    constituency_id: UUID | None,
    start: date | None,
    end: date | None,
    limit: int,
    offset: int,
    policy: SuppressionPolicy | None = None,
) -> list[BoothCoverage]:
    """Return grouped operational counts per booth; never materializes response rows."""
    rows = query_booth_operational_counts(
        db,
        booth_ids=booth_ids,
        constituency_id=constituency_id,
        start=start,
        end=end,
        limit=limit,
        offset=offset,
    )
    calculated_at = datetime.now(UTC)
    return [
        BoothCoverage(
            booth_id=row.booth_id,
            booth_code=row.booth_code,
            metrics=_booth_counts_to_metrics(
                row,
                start=start,
                end=end,
                calculated_at=calculated_at,
                policy=policy,
            ),
        )
        for row in rows
    ]


def get_operational_coverage_report(
    db: Session,
    *,
    authorized_booth_ids: set[UUID],
    scoped_booth_ids: set[UUID],
    constituency_id: UUID | None,
    start: date | None,
    end: date | None,
    limit: int,
    offset: int,
    policy: SuppressionPolicy = DEFAULT_POLICY,
) -> OperationalCoverageResponse:
    """Build privacy-suppressed operational summary + booth-level coverage report."""
    calculated_at = datetime.now(UTC)
    all_scoped_rows = query_booth_operational_counts(
        db,
        booth_ids=scoped_booth_ids,
        constituency_id=constituency_id,
        start=start,
        end=end,
    )
    # Differencing guard when a subset filter (booth_id or period window) is applied
    is_filtered = scoped_booth_ids != authorized_booth_ids or start is not None or end is not None
    diff_risk = False
    if is_filtered:
        full_rows = query_booth_operational_counts(
            db,
            booth_ids=authorized_booth_ids,
            constituency_id=None,
            start=None,
            end=None,
        )
        full_total = sum(r.total_references for r in full_rows)
        subset_total = sum(r.total_references for r in all_scoped_rows)
        diff_risk = check_differencing_risk(
            full_scope_total=full_total, subset_total=subset_total, policy=policy
        )

    tot_refs = sum(r.total_references for r in all_scoped_rows)
    tot_unassigned = sum(r.unassigned_references for r in all_scoped_rows)
    tot_assigned = sum(r.assigned_references for r in all_scoped_rows)
    tot_pending = sum(r.pending_assignments for r in all_scoped_rows)
    tot_declined = sum(r.declined_assignments for r in all_scoped_rows)
    tot_v1 = sum(r.submitted_v1 for r in all_scoped_rows)
    tot_elig_v2 = sum(r.eligible_v2 for r in all_scoped_rows)
    tot_v2 = sum(r.submitted_v2 for r in all_scoped_rows)
    booths_total = len(all_scoped_rows)
    booths_active = sum(1 for r in all_scoped_rows if r.assigned_references > 0)

    summary_metrics = [
        _make_metric(
            METRIC_BOOTH_ACTIVE_COVERAGE,
            booths_active,
            booths_total,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=None,  # Booth count metadata is non-respondent operational structure
        ),
        _make_metric(
            METRIC_REFERENCES_ASSIGNED_SHARE,
            tot_assigned,
            tot_refs,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=diff_risk,
        ),
        _make_metric(
            METRIC_UNASSIGNED_REFERENCES,
            tot_unassigned,
            tot_refs,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=diff_risk,
        ),
        _make_metric(
            METRIC_VISIT_1_PROGRESS,
            tot_v1,
            tot_assigned,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=diff_risk,
        ),
        _make_metric(
            METRIC_VISIT_2_PROGRESS,
            tot_v2,
            tot_elig_v2,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=diff_risk,
        ),
        _make_metric(
            METRIC_PENDING_ASSIGNMENTS,
            tot_pending,
            tot_assigned,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=diff_risk,
        ),
        _make_metric(
            METRIC_DECLINED_CONSENT_SHARE,
            tot_declined,
            tot_assigned,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=diff_risk,
        ),
        _make_metric(
            METRIC_COMPLETED_SUBMISSIONS,
            tot_v1 + tot_v2,
            tot_assigned,
            start=start,
            end=end,
            calculated_at=calculated_at,
            policy=policy,
            force_differencing_risk=diff_risk,
        ),
    ]

    page_rows = all_scoped_rows[offset : offset + limit]
    items = [
        BoothCoverage(
            booth_id=row.booth_id,
            booth_code=row.booth_code,
            metrics=_booth_counts_to_metrics(
                row,
                start=start,
                end=end,
                calculated_at=calculated_at,
                policy=policy,
                force_differencing_risk=diff_risk,
            ),
        )
        for row in page_rows
    ]

    suppressed_count = sum(1 for m in summary_metrics if m.suppressed) + sum(
        1 for item in items for m in item.metrics if m.suppressed
    )

    return OperationalCoverageResponse(
        constituency_id=constituency_id,
        period_start=start,
        period_end=end,
        summary_metrics=summary_metrics,
        items=items,
        total_booths=booths_total,
        limit=limit,
        offset=offset,
        suppression=SuppressionMetadata(
            min_cell_size=policy.min_cell_size,
            policy_version=policy.policy_version,
            policy_status=policy.policy_status,
            complementary_suppression=policy.complementary_suppression,
            suppressed_cell_count=suppressed_count,
        ),
    )


def _suppress_question_distribution(
    primary: QuestionAggregateCounts,
    compare: QuestionAggregateCounts | None,
    *,
    policy: SuppressionPolicy,
    force_differencing_risk: bool,
) -> tuple[QuestionIssueDistribution, int]:
    suppressed_cells = 0
    total_count, total_sup, total_reason = suppress_count(primary.total_responses, policy=policy)
    if force_differencing_risk and primary.total_responses > 0:
        total_count, total_sup, total_reason = None, True, "differencing_risk"

    force_reason = (
        "differencing_risk" if force_differencing_risk else (total_reason if total_sup else None)
    )
    primary_cells = apply_partition_suppression(
        [(code, cnt) for code, _label, cnt in primary.categories],
        policy=policy,
        force_suppress_reason=force_reason,
    )

    compare_map: dict[str, int | None] = {}
    compare_total: int | None = None
    if compare is not None:
        compare_total, cmp_tot_sup, cmp_tot_reason = suppress_count(
            compare.total_responses, policy=policy
        )
        cmp_cells = apply_partition_suppression(
            [(code, cnt) for code, _label, cnt in compare.categories],
            policy=policy,
            force_suppress_reason=cmp_tot_reason if cmp_tot_sup else None,
        )
        compare_map = {c.key: c.count for c in cmp_cells}

    categories_out: list[IssueCategoryCount] = []
    for (code, label, _raw), sc in zip(primary.categories, primary_cells, strict=True):
        if sc.suppressed:
            suppressed_cells += 1
        share: float | None = None
        if not sc.suppressed and sc.count is not None and not total_sup and total_count:
            share = round(sc.count / total_count, 4)

        cmp_count: int | None = None
        cmp_share: float | None = None
        delta_pp: float | None = None
        if compare is not None:
            cmp_count = compare_map.get(code)
            if cmp_count is not None and compare_total:
                cmp_share = round(cmp_count / compare_total, 4)
            if share is not None and cmp_share is not None:
                delta_pp = round((share - cmp_share) * 100, 1)

        categories_out.append(
            IssueCategoryCount(
                category_code=code,
                category_label=label,
                count=sc.count,
                share=share,
                suppressed=sc.suppressed,
                suppression_reason=sc.reason,
                comparison_count=cmp_count,
                comparison_share=cmp_share,
                period_delta_pp=delta_pp,
            )
        )

    if total_sup:
        suppressed_cells += 1

    return (
        QuestionIssueDistribution(
            survey_version_id=primary.survey_version_id,
            survey_code=primary.survey_code,
            survey_version_number=primary.survey_version_number,
            survey_title=primary.survey_title,
            question_id=primary.question_id,
            question_key=primary.question_key,
            prompt_text=primary.prompt_text,
            question_type=primary.question_type,
            visit_stage=primary.visit_stage,
            source_reference=(
                f"survey_version:{primary.survey_code}:v{primary.survey_version_number}:"
                f"{primary.question_key}"
            ),
            total_responses=total_count,
            total_suppressed=total_sup,
            suppression_reason=total_reason,
            categories=categories_out,
        ),
        suppressed_cells,
    )


def get_community_issues_report(
    db: Session,
    *,
    authorized_booth_ids: set[UUID],
    scoped_booth_ids: set[UUID],
    constituency_id: UUID | None,
    booth_id: UUID | None,
    survey_version_id: UUID | None,
    start: date | None,
    end: date | None,
    compare_start: date | None = None,
    compare_end: date | None = None,
    policy: SuppressionPolicy = DEFAULT_POLICY,
) -> CommunityIssuesResponse:
    """Return privacy-suppressed structured community issue frequencies and period deltas."""
    calculated_at = datetime.now(UTC)
    primary_rows = query_community_issue_counts(
        db,
        booth_ids=scoped_booth_ids,
        survey_version_id=survey_version_id,
        start=start,
        end=end,
    )

    is_filtered = scoped_booth_ids != authorized_booth_ids or start is not None or end is not None
    diff_risk_by_q: dict[UUID, bool] = {}
    if is_filtered and primary_rows:
        full_rows = query_community_issue_counts(
            db,
            booth_ids=authorized_booth_ids,
            survey_version_id=survey_version_id,
            start=None,
            end=None,
        )
        full_totals = {r.question_id: r.total_responses for r in full_rows}
        for r in primary_rows:
            diff_risk_by_q[r.question_id] = check_differencing_risk(
                full_scope_total=full_totals.get(r.question_id, 0),
                subset_total=r.total_responses,
                policy=policy,
            )

    compare_map: dict[UUID, QuestionAggregateCounts] = {}
    if compare_start is not None or compare_end is not None:
        compare_rows = query_community_issue_counts(
            db,
            booth_ids=scoped_booth_ids,
            survey_version_id=survey_version_id,
            start=compare_start,
            end=compare_end,
        )
        compare_map = {r.question_id: r for r in compare_rows}

    items: list[QuestionIssueDistribution] = []
    total_suppressed = 0
    for row in primary_rows:
        dist, sup_count = _suppress_question_distribution(
            row,
            compare_map.get(row.question_id),
            policy=policy,
            force_differencing_risk=diff_risk_by_q.get(row.question_id, False),
        )
        items.append(dist)
        total_suppressed += sup_count

    return CommunityIssuesResponse(
        constituency_id=constituency_id,
        booth_id=booth_id,
        survey_version_id=survey_version_id,
        period_start=start,
        period_end=end,
        compare_start=compare_start,
        compare_end=compare_end,
        calculated_at=calculated_at,
        items=items,
        suppression=SuppressionMetadata(
            min_cell_size=policy.min_cell_size,
            policy_version=policy.policy_version,
            policy_status=policy.policy_status,
            complementary_suppression=policy.complementary_suppression,
            suppressed_cell_count=total_suppressed,
        ),
    )


def get_evidence_based_insights(
    db: Session,
    *,
    authorized_booth_ids: set[UUID],
    scoped_booth_ids: set[UUID],
    constituency_id: UUID | None,
    booth_id: UUID | None,
    survey_version_id: UUID | None,
    start: date | None,
    end: date | None,
    compare_start: date | None = None,
    compare_end: date | None = None,
    policy: SuppressionPolicy = DEFAULT_POLICY,
) -> InsightsResponse:
    """Emit deterministic, evidence-backed insights derived from non-suppressed aggregates."""
    calculated_at = datetime.now(UTC)
    ops_rows = query_booth_operational_counts(
        db,
        booth_ids=scoped_booth_ids,
        constituency_id=constituency_id,
        start=start,
        end=end,
    )
    candidates = derive_operational_insights(
        constituency_id=constituency_id,
        period_start=start,
        period_end=end,
        calculated_at=calculated_at,
        booths_total=len(ops_rows),
        booths_with_assignments=sum(1 for r in ops_rows if r.assigned_references > 0),
        total_references=sum(r.total_references for r in ops_rows),
        assigned_references=sum(r.assigned_references for r in ops_rows),
        unassigned_references=sum(r.unassigned_references for r in ops_rows),
        submitted_v1=sum(r.submitted_v1 for r in ops_rows),
        eligible_v2=sum(r.eligible_v2 for r in ops_rows),
        submitted_v2=sum(r.submitted_v2 for r in ops_rows),
        policy=policy,
    )

    issues_report = get_community_issues_report(
        db,
        authorized_booth_ids=authorized_booth_ids,
        scoped_booth_ids=scoped_booth_ids,
        constituency_id=constituency_id,
        booth_id=booth_id,
        survey_version_id=survey_version_id,
        start=start,
        end=end,
        compare_start=compare_start,
        compare_end=compare_end,
        policy=policy,
    )
    for q_dist in issues_report.items:
        if q_dist.total_suppressed or q_dist.total_responses is None:
            continue
        visible = [
            (c.category_code, c.category_label, c.count, c.period_delta_pp)
            for c in q_dist.categories
            if not c.suppressed and c.count is not None
        ]
        candidates.extend(
            derive_issue_insights(
                survey_version_id=q_dist.survey_version_id,
                question_key=q_dist.question_key,
                question_prompt=q_dist.prompt_text,
                total_responses=q_dist.total_responses,
                visible_options=visible,
                constituency_id=constituency_id,
                booth_id=booth_id,
                period_start=start,
                period_end=end,
                calculated_at=calculated_at,
                policy=policy,
            )
        )

    return InsightsResponse(
        constituency_id=constituency_id,
        booth_id=booth_id,
        period_start=start,
        period_end=end,
        calculated_at=calculated_at,
        items=[
            InsightOut(
                insight_id=c.insight_id,
                category=c.category,
                description=c.description,
                metric_ids=list(c.metric_ids),
                numerator=c.numerator,
                denominator=c.denominator,
                constituency_id=c.constituency_id,
                booth_id=c.booth_id,
                period_start=c.period_start,
                period_end=c.period_end,
                calculated_at=c.calculated_at,
                evidence_refs=list(c.evidence_refs),
                data_quality_note=c.data_quality_note,
            )
            for c in candidates
        ],
        suppression=issues_report.suppression,
    )


class PostgresHistoricalContextAdapter:
    """Reads verified historical election events and separates constituency vs booth availability."""

    @staticmethod
    def _event_booth_reason(election_year: int, row_count: int) -> str:
        if row_count > 0:
            return f"Verified booth-level aggregate records available ({row_count} rows)."
        if election_year == 2022:
            return (
                "2022 booth-level Form 20 results are unavailable: the official PDF is a scanned "
                "image without machine-readable text; empty values are never substituted with zero."
            )
        if election_year in (2012, 2017):
            return (
                f"{election_year} Form 20 constituency totals are verified, but booth-level rows are "
                "unavailable in the current 48-booth table due to pre-split 46-booth numbering."
            )
        return (
            "No verified booth-level historical aggregate dataset has been imported for this event."
        )

    def get_context(
        self,
        db: Session,
        *,
        constituency_id: UUID | None,
        booth_id: UUID | None,
        allowed_constituency_ids: set[UUID],
    ) -> HistoricalContextResponse:
        target_const_ids = (
            {constituency_id}
            if constituency_id is not None and constituency_id in allowed_constituency_ids
            else allowed_constituency_ids
        )
        if not target_const_ids:
            return HistoricalContextResponse(constituency_id=constituency_id, booth_id=booth_id)

        events = list(
            db.scalars(
                select(ElectionEvent)
                .where(ElectionEvent.constituency_id.in_(target_const_ids))
                .order_by(ElectionEvent.election_year.desc(), ElectionEvent.created_at.desc())
            )
        )
        if not events:
            return HistoricalContextResponse(constituency_id=constituency_id, booth_id=booth_id)

        event = events[0]
        event_summaries: list[HistoricalEventSummary] = []
        any_const_available = False
        total_booth_rows = 0

        for ev in events:
            bq = (
                select(func.count())
                .select_from(BoothElectionResult)
                .where(BoothElectionResult.election_event_id == ev.id)
            )
            if booth_id is not None:
                bq = bq.where(BoothElectionResult.booth_id == booth_id)
            ev_booth_rows = int(db.scalar(bq) or 0)
            total_booth_rows += ev_booth_rows

            if ev.total_votes_polled is not None and ev.total_electors is not None:
                const_status = "available"
                any_const_available = True
            elif ev.total_electors is not None:
                const_status = "partial"
                any_const_available = True
            else:
                const_status = "unavailable"

            turnout = (
                round((ev.total_votes_polled / ev.total_electors) * 100, 2)
                if ev.total_votes_polled is not None and ev.total_electors and ev.total_electors > 0
                else None
            )
            event_summaries.append(
                HistoricalEventSummary(
                    election_year=ev.election_year,
                    election_type=ev.election_type,
                    title=ev.title,
                    total_electors=ev.total_electors,
                    total_votes_polled=ev.total_votes_polled,
                    turnout_pct=turnout,
                    constituency_aggregate_status=const_status,  # type: ignore[arg-type]
                    booth_level_status="available" if ev_booth_rows > 0 else "unavailable",
                    booth_level_reason=self._event_booth_reason(ev.election_year, ev_booth_rows),
                    source_reference=ev.source_reference,
                    source_sha256=ev.source_sha256,
                )
            )

        if total_booth_rows == 0:
            return HistoricalContextResponse(
                status="unavailable",
                reason=(
                    "Constituency-level historical event aggregates are available, but verified "
                    "booth-level aggregate results are unavailable (2012/2017 pre-split 46-booth "
                    "numbering alignment unresolved; 2022 Form 20 PDF extraction blocked). "
                    "Empty results are never represented as zero."
                ),
                constituency_id=constituency_id or event.constituency_id,
                booth_id=booth_id,
                source_reference=None,
                source_sha256=None,
                election_year=event.election_year,
                election_type=event.election_type,
                observation_period=str(event.election_year),
                constituency_aggregate_status="available" if any_const_available else "unavailable",
                booth_level_status="unavailable",
                historical_events=event_summaries,
            )

        return HistoricalContextResponse(
            status="available",
            reason=f"Verified aggregate dataset available ({total_booth_rows} booth-candidate records).",
            constituency_id=event.constituency_id,
            booth_id=booth_id,
            source_reference=event.source_reference,
            source_sha256=event.source_sha256,
            election_year=event.election_year,
            election_type=event.election_type,
            observation_period=str(event.election_year),
            constituency_aggregate_status="available" if any_const_available else "unavailable",
            booth_level_status="available",
            historical_events=event_summaries,
        )


def get_elector_summary_report(
    db: Session,
    *,
    allowed_constituency_ids: set[UUID],
    constituency_id: UUID | None = None,
    roll_year: int | None = None,
    roll_type: str | None = None,
) -> ElectorSummaryResponse:
    """Return verified non-personal constituency elector summary snapshots in authorised scope."""
    if not allowed_constituency_ids:
        return ElectorSummaryResponse(
            status="unavailable",
            constituency_id=constituency_id,
            roll_year=roll_year,
            roll_type=roll_type,  # type: ignore[arg-type]
        )

    stmt = (
        select(ConstituencyElectorSummary, Constituency)
        .join(Constituency, Constituency.id == ConstituencyElectorSummary.constituency_id)
        .where(ConstituencyElectorSummary.constituency_id.in_(allowed_constituency_ids))
    )
    if constituency_id is not None:
        stmt = stmt.where(ConstituencyElectorSummary.constituency_id == constituency_id)
    if roll_year is not None:
        stmt = stmt.where(ConstituencyElectorSummary.roll_year == roll_year)
    if roll_type is not None:
        stmt = stmt.where(ConstituencyElectorSummary.roll_type == roll_type)

    stmt = stmt.order_by(
        ConstituencyElectorSummary.roll_year.desc(),
        ConstituencyElectorSummary.roll_type.desc(),
        ConstituencyElectorSummary.created_at.desc(),
    )

    rows = db.execute(stmt).all()
    snapshots: list[ElectorSummaryItem] = []
    for summary, const in rows:
        tot = summary.total_electors
        snapshots.append(
            ElectorSummaryItem(
                summary_id=summary.id,
                constituency_id=summary.constituency_id,
                constituency_code=const.code,
                constituency_name=const.name,
                roll_year=summary.roll_year,
                roll_type=summary.roll_type,  # type: ignore[arg-type]
                publication_date=summary.publication_date,
                total_electors=tot,
                male_electors=summary.male_electors,
                female_electors=summary.female_electors,
                third_gender_electors=summary.third_gender_electors,
                male_share=round(summary.male_electors / tot, 4) if tot > 0 else None,
                female_share=round(summary.female_electors / tot, 4) if tot > 0 else None,
                third_gender_share=(
                    round(summary.third_gender_electors / tot, 4) if tot > 0 else None
                ),
                publisher=summary.publisher,
                source_url=summary.source_url,
                source_sha256=summary.source_sha256,
                retrieval_date=summary.retrieval_date,
                verification_status=summary.verification_status,  # type: ignore[arg-type]
            )
        )

    if not snapshots:
        return ElectorSummaryResponse(
            status="unavailable",
            constituency_id=constituency_id,
            roll_year=roll_year,
            roll_type=roll_type,  # type: ignore[arg-type]
        )

    return ElectorSummaryResponse(
        status="available",
        constituency_id=constituency_id or snapshots[0].constituency_id,
        roll_year=roll_year or snapshots[0].roll_year,
        roll_type=roll_type or snapshots[0].roll_type,  # type: ignore[arg-type]
        latest=snapshots[0],
        snapshots=snapshots,
    )


DEFAULT_HISTORICAL_PORT: HistoricalContextPort = PostgresHistoricalContextAdapter()


def get_historical_context_report(
    db: Session,
    *,
    constituency_id: UUID | None,
    booth_id: UUID | None,
    scoped_booth_ids: set[UUID],
    port: HistoricalContextPort = DEFAULT_HISTORICAL_PORT,
) -> HistoricalContextResponse:
    """Resolve historical context availability without fabricating zero counts."""
    allowed_constituencies: set[UUID] = set()
    if scoped_booth_ids:
        allowed_constituencies = set(
            db.scalars(select(Booth.constituency_id).where(Booth.id.in_(scoped_booth_ids)))
        )
    return port.get_context(
        db,
        constituency_id=constituency_id,
        booth_id=booth_id,
        allowed_constituency_ids=allowed_constituencies,
    )
