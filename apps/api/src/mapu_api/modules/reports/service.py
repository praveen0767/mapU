"""Reporting service assembling authorised aggregate payloads from the Intelligence Engine."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.modules.intelligence.domain.metrics import METRIC_DEFINITIONS
from mapu_api.modules.intelligence.schemas import (
    CommunityIssuesResponse,
    HistoricalContextResponse,
    InsightsResponse,
    OperationalCoverageResponse,
)
from mapu_api.modules.intelligence.services import (
    get_community_issues_report,
    get_evidence_based_insights,
    get_historical_context_report,
    get_operational_coverage_report,
)
from mapu_api.modules.organisation.models import Booth, Constituency
from mapu_api.modules.reports.schemas import DriveIntegrationStatusOut, ReportPreviewOut

MAX_REPORT_BOOTHS = 100

WORKSHEET_NAMES: list[str] = [
    "Executive Summary",
    "Booth Coverage",
    "Assignment Progress",
    "Survey Completion",
    "Community Issues",
    "Evidence & Insights",
    "Historical Context",
    "Data Dictionary & Sources",
]


@dataclass(frozen=True)
class AssembledReport:
    constituency_code: str
    constituency_name: str
    scope_label: str
    period_start: date | None
    period_end: date | None
    generated_at: datetime
    booth_names_by_code: dict[str, str]
    operational: OperationalCoverageResponse
    community_issues: CommunityIssuesResponse
    insights: InsightsResponse
    historical_context: HistoricalContextResponse
    drive_status: DriveIntegrationStatusOut


def get_drive_integration_status() -> DriveIntegrationStatusOut:
    """Google Drive OAuth/credentials are not configured in local development."""
    return DriveIntegrationStatusOut()


def assemble_constituency_report(
    db: Session,
    *,
    authorized_booth_ids: set[UUID],
    scoped_booth_ids: set[UUID],
    constituency_id: UUID | None,
    booth_id: UUID | None,
    survey_version_id: UUID | None,
    period_start: date | None,
    period_end: date | None,
) -> AssembledReport:
    """Gather all report sections strictly from existing Intelligence Engine services."""
    generated_at = datetime.now(UTC)

    # Resolve non-identifying constituency & booth labels for human-readable report headings
    c_code = "AUTHORISED-SCOPE"
    c_name = "All Authorised Constituencies"
    if constituency_id is not None:
        const_row = db.get(Constituency, constituency_id)
        if const_row is not None:
            c_code = const_row.code
            c_name = const_row.name

    booth_names_by_code: dict[str, str] = {}
    scope_label = f"{c_code} — {c_name}"
    if scoped_booth_ids:
        for b in db.scalars(select(Booth).where(Booth.id.in_(scoped_booth_ids))):
            booth_names_by_code[b.code] = b.display_name
        if booth_id is not None:
            selected_b = db.get(Booth, booth_id)
            if selected_b is not None:
                scope_label = f"{c_code} / Booth {selected_b.code} ({selected_b.display_name})"

    operational = get_operational_coverage_report(
        db,
        authorized_booth_ids=authorized_booth_ids,
        scoped_booth_ids=scoped_booth_ids,
        constituency_id=constituency_id,
        start=period_start,
        end=period_end,
        limit=MAX_REPORT_BOOTHS,
        offset=0,
    )
    community_issues = get_community_issues_report(
        db,
        authorized_booth_ids=authorized_booth_ids,
        scoped_booth_ids=scoped_booth_ids,
        constituency_id=constituency_id,
        booth_id=booth_id,
        survey_version_id=survey_version_id,
        start=period_start,
        end=period_end,
    )
    insights = get_evidence_based_insights(
        db,
        authorized_booth_ids=authorized_booth_ids,
        scoped_booth_ids=scoped_booth_ids,
        constituency_id=constituency_id,
        booth_id=booth_id,
        survey_version_id=survey_version_id,
        start=period_start,
        end=period_end,
    )
    historical_context = get_historical_context_report(
        db,
        constituency_id=constituency_id,
        booth_id=booth_id,
        scoped_booth_ids=scoped_booth_ids,
    )

    return AssembledReport(
        constituency_code=c_code,
        constituency_name=c_name,
        scope_label=scope_label,
        period_start=period_start,
        period_end=period_end,
        generated_at=generated_at,
        booth_names_by_code=booth_names_by_code,
        operational=operational,
        community_issues=community_issues,
        insights=insights,
        historical_context=historical_context,
        drive_status=get_drive_integration_status(),
    )


def to_report_preview(report: AssembledReport) -> ReportPreviewOut:
    return ReportPreviewOut(
        constituency_code=report.constituency_code,
        constituency_name=report.constituency_name,
        scope_label=report.scope_label,
        period_start=report.period_start,
        period_end=report.period_end,
        generated_at=report.generated_at,
        worksheet_names=list(WORKSHEET_NAMES),
        operational=report.operational,
        community_issues=report.community_issues,
        insights=report.insights,
        historical_context=report.historical_context,
        drive_status=report.drive_status,
    )


def get_metric_definitions_list() -> list[dict[str, str]]:
    return [
        {
            "metric_id": d.metric_id,
            "domain": d.domain,
            "label": d.label,
            "definition": d.definition,
            "numerator_label": d.numerator_label,
            "denominator_label": d.denominator_label,
            "unit": d.unit,
        }
        for d in METRIC_DEFINITIONS.values()
    ]
