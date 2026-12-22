"""Deterministic, evidence-linked insight generation rules.

Rules emit insights strictly from verified, non-suppressed aggregate metrics.
Never invents statistical significance, confidence scores, or political inferences.
"""

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from mapu_api.modules.intelligence.domain.metrics import (
    METRIC_BOOTH_ACTIVE_COVERAGE,
    METRIC_ISSUE_OPTION_SHARE,
    METRIC_ISSUE_PERIOD_DELTA,
    METRIC_UNASSIGNED_REFERENCES,
    METRIC_VISIT_1_PROGRESS,
    METRIC_VISIT_2_PROGRESS,
)
from mapu_api.modules.intelligence.domain.suppression import SuppressionPolicy


@dataclass(frozen=True)
class InsightCandidate:
    insight_id: str
    category: str
    description: str
    metric_ids: tuple[str, ...]
    numerator: int
    denominator: int
    constituency_id: UUID | None
    booth_id: UUID | None
    period_start: date | None
    period_end: date | None
    calculated_at: datetime
    evidence_refs: tuple[str, ...]
    data_quality_note: str


def _scope_tag(constituency_id: UUID | None, booth_id: UUID | None) -> str:
    if booth_id is not None:
        return f"booth:{booth_id}"
    if constituency_id is not None:
        return f"constituency:{constituency_id}"
    return "authorised_scope"


def _period_tag(period_start: date | None, period_end: date | None) -> str:
    start_s = period_start.isoformat() if period_start else "all"
    end_s = period_end.isoformat() if period_end else "all"
    return f"{start_s}_{end_s}"


def derive_operational_insights(
    *,
    constituency_id: UUID | None,
    period_start: date | None,
    period_end: date | None,
    calculated_at: datetime,
    booths_total: int,
    booths_with_assignments: int,
    total_references: int,
    assigned_references: int,
    unassigned_references: int,
    submitted_v1: int,
    eligible_v2: int,
    submitted_v2: int,
    policy: SuppressionPolicy,
) -> list[InsightCandidate]:
    """Generate deterministic operational insights when denominators meet minimum thresholds."""
    insights: list[InsightCandidate] = []
    scope_id = _scope_tag(constituency_id, None)
    period_id = _period_tag(period_start, period_end)

    # Rule 1: Booth assignment coverage gap
    if booths_total > 0 and booths_with_assignments < booths_total:
        uncovered = booths_total - booths_with_assignments
        insights.append(
            InsightCandidate(
                insight_id=f"ops.booth_coverage_gap.{scope_id}.{period_id}",
                category="operational_coverage",
                description=(
                    f"{booths_with_assignments} of {booths_total} authorised booths have at least "
                    f"one current assignment ({uncovered} booth(s) have no active assignments)."
                ),
                metric_ids=(METRIC_BOOTH_ACTIVE_COVERAGE,),
                numerator=booths_with_assignments,
                denominator=booths_total,
                constituency_id=constituency_id,
                booth_id=None,
                period_start=period_start,
                period_end=period_end,
                calculated_at=calculated_at,
                evidence_refs=(f"metric:{METRIC_BOOTH_ACTIVE_COVERAGE}:{scope_id}",),
                data_quality_note=(
                    "Operational booth count only; does not measure population coverage or "
                    "survey representativeness."
                ),
            )
        )

    # Rule 2: Unassigned reference backlog (only when cohort >= min_cell_size)
    if total_references >= policy.min_cell_size and unassigned_references >= policy.min_cell_size:
        pct = round((unassigned_references / total_references) * 100, 1)
        insights.append(
            InsightCandidate(
                insight_id=f"ops.unassigned_backlog.{scope_id}.{period_id}",
                category="workload_balance",
                description=(
                    f"{unassigned_references} of {total_references} references ({pct}%) remain "
                    "unassigned (status=available) in the selected cohort."
                ),
                metric_ids=(METRIC_UNASSIGNED_REFERENCES,),
                numerator=unassigned_references,
                denominator=total_references,
                constituency_id=constituency_id,
                booth_id=None,
                period_start=period_start,
                period_end=period_end,
                calculated_at=calculated_at,
                evidence_refs=(f"metric:{METRIC_UNASSIGNED_REFERENCES}:{scope_id}",),
                data_quality_note=(
                    f"Derived from cohort count >= {policy.min_cell_size}; subject to provisional "
                    f"suppression policy ({policy.policy_version})."
                ),
            )
        )

    # Rule 3: Visit 1 completion summary (only when assigned >= min_cell_size and non-suppressed)
    if (
        assigned_references >= policy.min_cell_size
        and (submitted_v1 == 0 or submitted_v1 >= policy.min_cell_size)
        and (
            assigned_references - submitted_v1 == 0
            or assigned_references - submitted_v1 >= policy.min_cell_size
        )
    ):
        pct = round((submitted_v1 / assigned_references) * 100, 1)
        insights.append(
            InsightCandidate(
                insight_id=f"ops.visit_1_completion.{scope_id}.{period_id}",
                category="survey_progress",
                description=(
                    f"Visit 1 submissions reached {submitted_v1} of {assigned_references} assigned "
                    f"references ({pct}%) in the selected period."
                ),
                metric_ids=(METRIC_VISIT_1_PROGRESS,),
                numerator=submitted_v1,
                denominator=assigned_references,
                constituency_id=constituency_id,
                booth_id=None,
                period_start=period_start,
                period_end=period_end,
                calculated_at=calculated_at,
                evidence_refs=(f"metric:{METRIC_VISIT_1_PROGRESS}:{scope_id}",),
                data_quality_note=(
                    "Denominator includes current assigned references in cohort; voluntary "
                    "declines do not produce response-bearing visits."
                ),
            )
        )

    # Rule 4: Visit 2 follow-up completion summary
    if (
        eligible_v2 >= policy.min_cell_size
        and (submitted_v2 == 0 or submitted_v2 >= policy.min_cell_size)
        and (eligible_v2 - submitted_v2 == 0 or eligible_v2 - submitted_v2 >= policy.min_cell_size)
    ):
        pct = round((submitted_v2 / eligible_v2) * 100, 1)
        insights.append(
            InsightCandidate(
                insight_id=f"ops.visit_2_completion.{scope_id}.{period_id}",
                category="survey_progress",
                description=(
                    f"Visit 2 follow-up submissions reached {submitted_v2} of {eligible_v2} "
                    f"eligible references ({pct}%) with submitted Visit 1."
                ),
                metric_ids=(METRIC_VISIT_2_PROGRESS,),
                numerator=submitted_v2,
                denominator=eligible_v2,
                constituency_id=constituency_id,
                booth_id=None,
                period_start=period_start,
                period_end=period_end,
                calculated_at=calculated_at,
                evidence_refs=(f"metric:{METRIC_VISIT_2_PROGRESS}:{scope_id}",),
                data_quality_note=(
                    "Denominator counts only references with submitted Visit 1 in the selected "
                    "scope cohort."
                ),
            )
        )

    return insights


def derive_issue_insights(
    *,
    survey_version_id: UUID,
    question_key: str,
    question_prompt: str,
    total_responses: int,
    visible_options: list[tuple[str, str, int, float | None]],
    constituency_id: UUID | None,
    booth_id: UUID | None,
    period_start: date | None,
    period_end: date | None,
    calculated_at: datetime,
    policy: SuppressionPolicy,
) -> list[InsightCandidate]:
    """Emit a deterministic top-reported community issue insight only when safe to publish.

    visible_options items: (option_code, option_label, unsuppressed_count, period_delta_pp).
    """
    if total_responses < policy.min_cell_size or not visible_options:
        return []

    # Deterministic tie-breaking: highest count, then option_code ascending
    top_code, top_label, top_count, delta_pp = min(
        visible_options, key=lambda item: (-item[2], item[0])
    )
    pct = round((top_count / total_responses) * 100, 1)
    scope_id = _scope_tag(constituency_id, booth_id)
    period_id = _period_tag(period_start, period_end)

    metric_ids: tuple[str, ...] = (METRIC_ISSUE_OPTION_SHARE,)
    description = (
        f"For '{question_prompt}', '{top_label}' was the most frequently selected visible "
        f"response category ({top_count} of {total_responses} submitted responses, {pct}%)."
    )
    if delta_pp is not None:
        direction = (
            "increased" if delta_pp > 0 else "decreased" if delta_pp < 0 else "was unchanged"
        )
        if delta_pp != 0:
            description += (
                f" Share {direction} by {abs(delta_pp):.1f} percentage points versus the "
                "comparison period."
            )
        else:
            description += " Share was unchanged versus the comparison period."
        metric_ids = (METRIC_ISSUE_OPTION_SHARE, METRIC_ISSUE_PERIOD_DELTA)

    return [
        InsightCandidate(
            insight_id=f"issue.top_category.{survey_version_id}.{question_key}.{scope_id}.{period_id}",
            category="community_issues",
            description=description,
            metric_ids=metric_ids,
            numerator=top_count,
            denominator=total_responses,
            constituency_id=constituency_id,
            booth_id=booth_id,
            period_start=period_start,
            period_end=period_end,
            calculated_at=calculated_at,
            evidence_refs=(
                f"survey_version:{survey_version_id}",
                f"question:{question_key}",
                f"option:{top_code}",
            ),
            data_quality_note=(
                "Descriptive count within collected voluntary sample only; not a representative "
                "constituency estimate. Categories below privacy suppression threshold are omitted."
            ),
        )
    ]
