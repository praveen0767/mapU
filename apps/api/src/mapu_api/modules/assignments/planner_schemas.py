from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

DailyAssignmentStatus = Literal["assigned", "accepted", "in_progress", "completed", "cancelled"]


class DailyAssignmentCreateRequest(BaseModel):
    assignment_date: date | None = None  # Defaults to tomorrow in Asia/Kolkata
    booth_id: UUID
    field_worker_id: UUID
    instruction: str | None = Field(default=None, max_length=500)


class DailyAssignmentUpdateRequest(BaseModel):
    assignment_date: date | None = None
    field_worker_id: UUID | None = None
    instruction: str | None = Field(default=None, max_length=500)


class DailyAssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    assignment_date: date
    booth_id: UUID
    booth_code: str
    booth_short: str
    booth_name: str
    constituency_code: str
    field_worker_id: UUID
    field_worker_name: str
    field_worker_email: str
    assigned_by: UUID
    assigned_by_name: str | None = None
    status: DailyAssignmentStatus
    instruction: str | None = None
    cancelled_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class UnassignedBoothOut(BaseModel):
    id: UUID
    code: str
    booth_short: str
    display_name: str
    constituency_code: str


class UnassignedSurveyorOut(BaseModel):
    id: UUID
    display_name: str
    email: str


class DailyPlannerViewOut(BaseModel):
    assignment_date: date
    default_tomorrow_ist: date
    assignments: list[DailyAssignmentOut]
    unassigned_booths: list[UnassignedBoothOut]
    unassigned_surveyors: list[UnassignedSurveyorOut]
    all_booths_count: int
    all_surveyors_count: int
