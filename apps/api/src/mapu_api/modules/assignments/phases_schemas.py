from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

PhaseStatus = Literal["draft", "active", "paused", "completed", "cancelled"]
PhaseBoothStatus = Literal["pending", "in_progress", "completed"]


class SurveyPhaseCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    constituency_id: UUID
    planned_start_date: date | None = None
    target_completion_date: date | None = None
    booth_ids: list[UUID] = Field(default_factory=list)
    field_worker_ids: list[UUID] = Field(default_factory=list)


class SurveyPhaseBoothsAddRequest(BaseModel):
    booth_ids: list[UUID] = Field(min_length=1)


class SurveyPhaseSurveyorsAddRequest(BaseModel):
    field_worker_ids: list[UUID] = Field(min_length=1)


class SurveyPhaseActionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class SurveyPhaseScheduleUpdateRequest(BaseModel):
    planned_start_date: date | None = None
    target_completion_date: date | None = None
    reason: str | None = Field(default=None, max_length=500)


class PhaseBoothProgressOut(BaseModel):
    booth_id: UUID
    booth_code: str
    booth_name: str
    booth_short: str
    status: PhaseBoothStatus
    total_electors: int
    completed_unique_voters: int
    family_submissions: int
    pending_voters: int
    coverage_pct: float
    last_activity_at: datetime | None = None
    completed_at: datetime | None = None
    completion_reason: str | None = None


class PhaseSurveyorOut(BaseModel):
    field_worker_id: UUID
    display_name: str
    username: str | None = None
    status: Literal["active", "removed"]
    assigned_at: datetime
    removed_at: datetime | None = None


class SurveyPhaseSummaryOut(BaseModel):
    id: UUID
    code: str
    name: str
    description: str | None = None
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    status: PhaseStatus
    planned_start_date: date | None = None
    target_completion_date: date | None = None
    activated_at: datetime | None = None
    completed_at: datetime | None = None
    total_booths: int
    completed_booths: int
    pending_booths: int
    active_surveyor_count: int
    total_electors: int
    completed_unique_voters: int
    coverage_pct: float
    booth_codes: list[str]
    created_at: datetime
    updated_at: datetime


class SurveyPhaseDetailOut(SurveyPhaseSummaryOut):
    completion_reason: str | None = None
    booths: list[PhaseBoothProgressOut]
    surveyors: list[PhaseSurveyorOut]
