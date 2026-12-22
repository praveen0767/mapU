from datetime import UTC, date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SuppressionMetadata(BaseModel):
    model_config = ConfigDict(frozen=True)

    min_cell_size: int
    policy_version: str
    policy_status: str
    complementary_suppression: bool
    suppressed_cell_count: int = 0


class MetricDefinitionOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    metric_id: str
    domain: str
    label: str
    definition: str
    numerator_label: str
    denominator_label: str
    unit: str


class MetricValue(BaseModel):
    model_config = ConfigDict(frozen=True)

    metric_id: str
    numerator: int | None
    denominator: int | None
    ratio: float | None = None
    definition: str
    period_start: date | None
    period_end: date | None
    calculated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    suppressed: bool = False
    suppression_reason: str | None = None


class BoothCoverage(BaseModel):
    booth_id: UUID
    booth_code: str
    metrics: list[MetricValue]


class OperationalCoverageResponse(BaseModel):
    constituency_id: UUID | None
    period_start: date | None
    period_end: date | None
    summary_metrics: list[MetricValue] = []
    items: list[BoothCoverage]
    total_booths: int = 0
    limit: int
    offset: int
    suppression: SuppressionMetadata | None = None
    limitations: str = (
        "Counts reflect operational workflow records only and do not represent a "
        "population estimate. Provisional suppression policy pending Privacy Owner approval."
    )


class IssueCategoryCount(BaseModel):
    model_config = ConfigDict(frozen=True)

    category_code: str
    category_label: str
    count: int | None
    share: float | None
    suppressed: bool
    suppression_reason: str | None = None
    comparison_count: int | None = None
    comparison_share: float | None = None
    period_delta_pp: float | None = None


class QuestionIssueDistribution(BaseModel):
    survey_version_id: UUID
    survey_code: str
    survey_version_number: int
    survey_title: str
    question_id: UUID
    question_key: str
    prompt_text: str
    question_type: str
    visit_stage: str
    source_reference: str = ""
    total_responses: int | None
    total_suppressed: bool
    suppression_reason: str | None = None
    categories: list[IssueCategoryCount]


class CommunityIssuesResponse(BaseModel):
    constituency_id: UUID | None
    booth_id: UUID | None
    survey_version_id: UUID | None
    period_start: date | None
    period_end: date | None
    compare_start: date | None = None
    compare_end: date | None = None
    calculated_at: datetime
    items: list[QuestionIssueDistribution]
    suppression: SuppressionMetadata
    limitations: str = (
        "Aggregated from submitted structured survey responses in the collected voluntary "
        "sample only. Free-text and individual responses are never exposed."
    )


class InsightOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    insight_id: str
    category: str
    description: str
    metric_ids: list[str]
    numerator: int
    denominator: int
    constituency_id: UUID | None
    booth_id: UUID | None
    period_start: date | None
    period_end: date | None
    calculated_at: datetime
    evidence_refs: list[str]
    data_quality_note: str


class InsightsResponse(BaseModel):
    constituency_id: UUID | None
    booth_id: UUID | None
    period_start: date | None
    period_end: date | None
    calculated_at: datetime
    items: list[InsightOut]
    suppression: SuppressionMetadata


class HistoricalEventSummary(BaseModel):
    model_config = ConfigDict(frozen=True)

    election_year: int
    election_type: str
    title: str
    total_electors: int | None = None
    total_votes_polled: int | None = None
    turnout_pct: float | None = None
    constituency_aggregate_status: Literal["available", "partial", "unavailable"] = "unavailable"
    booth_level_status: Literal["available", "unavailable"] = "unavailable"
    booth_level_reason: str
    source_reference: str
    source_sha256: str | None = None


class HistoricalContextResponse(BaseModel):
    status: Literal["available", "unavailable"] = "unavailable"
    reason: str = (
        "No verified booth-level historical aggregate dataset has been imported for this scope. "
        "Empty historical results are not represented as zero."
    )
    constituency_id: UUID | None
    booth_id: UUID | None
    source_reference: str | None = None
    source_sha256: str | None = None
    election_year: int | None = None
    election_type: str | None = None
    observation_period: str | None = None
    constituency_aggregate_status: Literal["available", "partial", "unavailable"] = "unavailable"
    booth_level_status: Literal["available", "unavailable"] = "unavailable"
    historical_events: list[HistoricalEventSummary] = []


class ElectorSummaryItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    summary_id: UUID
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    roll_year: int
    roll_type: Literal["draft", "final"]
    publication_date: str | None = None
    total_electors: int
    male_electors: int
    female_electors: int
    third_gender_electors: int
    male_share: float | None = None
    female_share: float | None = None
    third_gender_share: float | None = None
    publisher: str
    source_url: str
    source_sha256: str
    retrieval_date: datetime
    verification_status: Literal["verified", "provisional", "unverified"]


class ElectorSummaryResponse(BaseModel):
    status: Literal["available", "unavailable"] = "unavailable"
    constituency_id: UUID | None = None
    roll_year: int | None = None
    roll_type: Literal["draft", "final"] | None = None
    latest: ElectorSummaryItem | None = None
    snapshots: list[ElectorSummaryItem] = []
    limitations: str = (
        "Official electoral roll aggregate counts reflect registered electors only and are "
        "strictly distinct from historical votes polled and operational survey respondents."
    )


# ---------------------------------------------------------------------------
# Constituency overview and booth registry (PostgreSQL-authoritative)
# ---------------------------------------------------------------------------

AvailabilityState = Literal["available", "partial", "unavailable"]


class ConstituencyOperationalSummary(BaseModel):
    model_config = ConfigDict(frozen=True)

    household_references_total: int
    assignments_total: int
    active_assignments: int
    booths_with_active_assignments: int
    visits_submitted: int
    activity_status: Literal["no_records", "records_present"]


class ConstituencyOverviewItem(BaseModel):
    constituency_id: UUID
    code: str
    name: str
    status: str
    source_reference: str | None = None
    booth_count: int
    active_booth_count: int
    booths_with_source_reference: int
    booths_with_verified_coordinates: int = 0
    coordinate_status: AvailabilityState
    registry_last_updated_at: datetime | None = None
    elector_summary: ElectorSummaryItem | None = None
    elector_geographic_level: Literal["constituency"] = "constituency"
    booth_level_elector_status: AvailabilityState = "unavailable"
    historical_event_years: list[int] = []
    booth_level_history_status: AvailabilityState = "unavailable"
    operational: ConstituencyOperationalSummary
    unavailable_fields: list[str] = []


class ConstituencyOverviewResponse(BaseModel):
    status: Literal["available", "unavailable"]
    generated_at: datetime
    items: list[ConstituencyOverviewItem]
    limitations: str = (
        "Registry counts come from PostgreSQL. Operational records are workflow records only "
        "and are never a population estimate. Missing source fields are listed explicitly."
    )


class BoothRegistryItem(BaseModel):
    booth_id: UUID
    constituency_id: UUID
    constituency_code: str
    code: str
    display_name: str
    booth_short: str = "N/A"
    elector_count: int = 0
    status: str
    source_reference: str | None = None
    verification_status: Literal["source_referenced", "unreferenced"]
    coordinate_status: Literal["unavailable", "verified"] = "unavailable"
    updated_at: datetime


class BoothRegistrySummary(BaseModel):
    total: int
    active: int
    with_source_reference: int
    without_source_reference: int
    with_verified_coordinates: int = 0
    without_verified_coordinates: int
    total_electors: int = 0


class BoothRegistryResponse(BaseModel):
    items: list[BoothRegistryItem]
    total: int
    limit: int
    offset: int
    summary: BoothRegistrySummary
    sort: str = "code:asc"
    unavailable_fields: list[str] = [
        "booth_coordinates",
        "polling_station_location_description",
        "booth_level_elector_aggregates",
    ]
