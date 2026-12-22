from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from mapu_api.modules.intelligence.schemas import (
    CommunityIssuesResponse,
    HistoricalContextResponse,
    InsightsResponse,
    OperationalCoverageResponse,
)


class ReportRequest(BaseModel):
    constituency_id: UUID | None = None
    booth_id: UUID | None = None
    survey_version_id: UUID | None = None
    period_start: date | None = None
    period_end: date | None = None


class DriveIntegrationStatusOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    configured: bool = False
    status: Literal["pending_configuration", "configured"] = "pending_configuration"
    message: str = (
        "Google Drive upload integration is not configured in local development. "
        "Local XLSX download is active and independent of Drive."
    )


class ReportPreviewOut(BaseModel):
    constituency_code: str
    constituency_name: str
    scope_label: str
    period_start: date | None
    period_end: date | None
    generated_at: datetime
    worksheet_names: list[str]
    operational: OperationalCoverageResponse
    community_issues: CommunityIssuesResponse
    insights: InsightsResponse
    historical_context: HistoricalContextResponse
    drive_status: DriveIntegrationStatusOut
