"""Canonical metric definitions for the deterministic Intelligence Engine."""

from dataclasses import dataclass


@dataclass(frozen=True)
class MetricDefinition:
    metric_id: str
    domain: str
    label: str
    definition: str
    numerator_label: str
    denominator_label: str
    unit: str


METRIC_REFERENCES_ASSIGNED_SHARE = "references_assigned_share"
METRIC_UNASSIGNED_REFERENCES = "unassigned_references"
METRIC_VISIT_1_PROGRESS = "visit_1_progress"
METRIC_VISIT_2_PROGRESS = "visit_2_progress"
METRIC_PENDING_ASSIGNMENTS = "pending_assignments"
METRIC_DECLINED_CONSENT_SHARE = "declined_consent_share"
METRIC_COMPLETED_SUBMISSIONS = "completed_submissions"
METRIC_BOOTH_ACTIVE_COVERAGE = "booth_active_coverage"
METRIC_ISSUE_OPTION_SHARE = "issue_option_share"
METRIC_ISSUE_YES_SHARE = "issue_yes_share"
METRIC_ISSUE_PERIOD_DELTA = "issue_period_delta"

METRIC_DEFINITIONS: dict[str, MetricDefinition] = {
    METRIC_REFERENCES_ASSIGNED_SHARE: MetricDefinition(
        metric_id=METRIC_REFERENCES_ASSIGNED_SHARE,
        domain="field_operations",
        label="Assigned Reference Share",
        definition=(
            "Distinct references in the selected reference-creation cohort with a current "
            "non-cancelled assignment / all references created in that cohort."
        ),
        numerator_label="Distinct references with active or terminal current assignment",
        denominator_label="All references created in the selected cohort",
        unit="ratio",
    ),
    METRIC_UNASSIGNED_REFERENCES: MetricDefinition(
        metric_id=METRIC_UNASSIGNED_REFERENCES,
        domain="field_operations",
        label="Unassigned References Share",
        definition=(
            "References in available status / all references created in the selected "
            "reference-creation cohort."
        ),
        numerator_label="Unassigned references (status=available)",
        denominator_label="All references created in the selected cohort",
        unit="ratio",
    ),
    METRIC_VISIT_1_PROGRESS: MetricDefinition(
        metric_id=METRIC_VISIT_1_PROGRESS,
        domain="field_operations",
        label="Visit 1 Completion Rate",
        definition=(
            "Distinct current assigned references with Visit 1 submitted during the selected "
            "date window / current assignments for references created in the selected cohort."
        ),
        numerator_label="Submitted Visit 1 records in period",
        denominator_label="Current assigned references in cohort",
        unit="ratio",
    ),
    METRIC_VISIT_2_PROGRESS: MetricDefinition(
        metric_id=METRIC_VISIT_2_PROGRESS,
        domain="field_operations",
        label="Visit 2 Completion Rate",
        definition=(
            "Distinct eligible current assignments with Visit 2 submitted during the selected "
            "date window / current cohort assignments with Visit 1 submitted (any date)."
        ),
        numerator_label="Submitted Visit 2 records in period",
        denominator_label="Eligible assignments with submitted Visit 1",
        unit="ratio",
    ),
    METRIC_PENDING_ASSIGNMENTS: MetricDefinition(
        metric_id=METRIC_PENDING_ASSIGNMENTS,
        domain="field_operations",
        label="Pending Assignments Share",
        definition=(
            "Current non-terminal assignments (assigned, pending, in_progress) for the "
            "selected reference cohort / current assigned references for that cohort."
        ),
        numerator_label="Non-terminal assignments",
        denominator_label="Current assigned references in cohort",
        unit="ratio",
    ),
    METRIC_DECLINED_CONSENT_SHARE: MetricDefinition(
        metric_id=METRIC_DECLINED_CONSENT_SHARE,
        domain="field_operations",
        label="Consent Declined Share",
        definition=(
            "Current assignments marked declined (no response-bearing visit created) / "
            "current assigned references in the selected cohort."
        ),
        numerator_label="Declined consent assignments",
        denominator_label="Current assigned references in cohort",
        unit="ratio",
    ),
    METRIC_COMPLETED_SUBMISSIONS: MetricDefinition(
        metric_id=METRIC_COMPLETED_SUBMISSIONS,
        domain="field_operations",
        label="Submitted Visit Volume",
        definition=(
            "Submitted Visit 1 and Visit 2 records during the selected date window / "
            "current assigned references for the selected cohort."
        ),
        numerator_label="Submitted Visit 1 + Visit 2 records in period",
        denominator_label="Current assigned references in cohort",
        unit="ratio",
    ),
    METRIC_BOOTH_ACTIVE_COVERAGE: MetricDefinition(
        metric_id=METRIC_BOOTH_ACTIVE_COVERAGE,
        domain="field_operations",
        label="Booths with Active Assignments",
        definition=(
            "Booths within the authorised scope that have at least one non-cancelled assignment "
            "/ total booths within the authorised scope."
        ),
        numerator_label="Booths with >= 1 assignment",
        denominator_label="Total booths in authorised scope",
        unit="ratio",
    ),
    METRIC_ISSUE_OPTION_SHARE: MetricDefinition(
        metric_id=METRIC_ISSUE_OPTION_SHARE,
        domain="community_issues",
        label="Structured Issue Option Frequency",
        definition=(
            "Count of submitted responses selecting a structured option / total submitted "
            "responses for that question in the selected scope and period."
        ),
        numerator_label="Submitted responses selecting option",
        denominator_label="Submitted responses answering question",
        unit="ratio",
    ),
    METRIC_ISSUE_YES_SHARE: MetricDefinition(
        metric_id=METRIC_ISSUE_YES_SHARE,
        domain="community_issues",
        label="Structured Yes/No Frequency",
        definition=(
            "Count of submitted yes or no responses / total submitted responses answering that "
            "yes/no question in the selected scope and period."
        ),
        numerator_label="Submitted responses with matching boolean value",
        denominator_label="Submitted responses answering question",
        unit="ratio",
    ),
    METRIC_ISSUE_PERIOD_DELTA: MetricDefinition(
        metric_id=METRIC_ISSUE_PERIOD_DELTA,
        domain="community_issues",
        label="Observation Period Share Change",
        definition=(
            "Percentage-point change in option share between the primary observation period and "
            "the comparison period (only reported when both periods clear suppression thresholds)."
        ),
        numerator_label="Primary period option count",
        denominator_label="Primary period question response count",
        unit="percentage_points",
    ),
}
