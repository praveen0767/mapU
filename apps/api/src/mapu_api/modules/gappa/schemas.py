from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

SupportedLocale = Literal["en", "kok", "hi"]
OutputMode = Literal["en", "hi", "kok_romi", "kok_devanagari"]
DataStatus = Literal["available", "partial", "suppressed", "unavailable", "denied"]


class GappaPageContext(BaseModel):
    route: str = Field(default="/intelligence", max_length=120)
    module: str = Field(default="intelligence", max_length=64)
    constituency_id: UUID | None = None
    booth_id: UUID | None = None
    survey_version_id: UUID | None = None
    period_start: date | None = None
    period_end: date | None = None
    map_layer: str | None = Field(default=None, max_length=64)
    insight_id: str | None = Field(default=None, max_length=160)


class GappaHistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class GappaChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1500)
    language: SupportedLocale = "en"
    output_mode: OutputMode | None = None
    context: GappaPageContext = Field(default_factory=GappaPageContext)
    history: list[GappaHistoryTurn] = Field(default_factory=list, max_length=8)


class GappaMetricItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    metric_id: str
    label: str
    value: float | None = None
    unit: str = "ratio"
    numerator: int | None = None
    denominator: int | None = None
    status: DataStatus = "available"
    period: str | None = None
    suppression_reason: str | None = None


class GappaCitationItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    evidence_id: str
    title: str
    source_type: Literal[
        "intelligence_metric",
        "approved_document",
        "historical_context",
        "database_registry",
        "data_governance",
    ]
    metric_id: str | None = None
    section: str | None = None
    source_path: str | None = None
    period: str | None = None
    scope: str | None = None


class GappaToolTrace(BaseModel):
    """Transparent record of a structured tool that actually executed for this answer."""

    model_config = ConfigDict(frozen=True)

    tool: str
    domain: str
    source: Literal["postgresql", "qdrant", "python_intelligence"]
    status: Literal["available", "partial", "unavailable", "denied"]
    scope: str | None = None
    records_returned: int | None = None
    retrieved_at: datetime
    note: str | None = None


class GappaUiAction(BaseModel):
    model_config = ConfigDict(frozen=True)

    action: Literal[
        "highlight_geographic_unit",
        "set_reporting_period",
        "set_map_layer",
        "open_metric_details",
        "open_evidence_panel",
        "open_report_preview",
    ]
    entity_id: str | None = None
    layer: str | None = None
    period_start: str | None = None
    period_end: str | None = None
    metric_id: str | None = None
    requires_confirmation: bool = False


class GappaChatResponse(BaseModel):
    answer: str
    language: SupportedLocale
    summary: str
    supporting_metrics: list[GappaMetricItem] = []
    evidence: list[GappaCitationItem] = []
    limitations: list[str] = []
    data_status: DataStatus = "available"
    suggested_followups: list[str] = []
    ui_actions: list[GappaUiAction] = []
    tool_trace: list[GappaToolTrace] = []
    answer_basis: Literal["postgresql", "qdrant", "postgresql+qdrant", "model_only"] = "model_only"
    provider_mode: Literal[
        "live_sarvam",
        "live_anthropic",
        "deterministic_tools_only",
        "refused_safety",
        "budget_exceeded",
    ]
    model_used: str | None = None
    soft_budget_alert: bool = False
    generated_at: datetime


class GappaStatusOut(BaseModel):
    enabled: bool
    provider: str
    provider_configured: bool
    llm_provider_configured: bool
    embedding_provider_configured: bool
    embedding_provider: str
    embedding_model: str
    embedding_request_successful: bool | None = None
    model: str
    retrieval_backend: Literal["qdrant", "local_allowlisted_index"]
    qdrant_configured: bool
    qdrant_reachable: bool
    qdrant_collection: str
    qdrant_collection_exists: bool
    qdrant_points_count: int
    rag_operational: bool
    rag_status: Literal[
        "operational",
        "degraded_unindexed",
        "degraded_no_embeddings",
        "degraded_embedding_failed",
        "unconfigured",
        "unreachable",
    ]
    translation_configured: bool
    supported_languages: list[SupportedLocale]
    monthly_limit_inr: Decimal
    soft_alert_inr: Decimal


class GappaFeedbackRequest(BaseModel):
    rating: Literal["helpful", "not_helpful", "inaccurate"]
    language: SupportedLocale = "en"
    category: str | None = Field(default=None, max_length=64)


class GappaBudgetSummaryOut(BaseModel):
    month: str
    estimated_cost_inr: Decimal
    reserved_cost_inr: Decimal
    total_committed_inr: Decimal
    monthly_limit_inr: Decimal
    soft_alert_inr: Decimal
    soft_alert_triggered: bool
    hard_limit_reached: bool
    translated_characters: int
    translation_char_limit: int
