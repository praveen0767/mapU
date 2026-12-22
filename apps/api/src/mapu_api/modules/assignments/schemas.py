from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReferenceBatchCreateRequest(BaseModel):
    booth_id: UUID
    count: int = Field(default=1, ge=1, le=50)
    is_synthetic: bool = True


class ReferenceUpdateRequest(BaseModel):
    status: Literal["available", "inactive"]


class HouseholdReferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    booth_id: UUID
    reference_code: str
    status: str
    is_synthetic: bool
    created_at: datetime
    updated_at: datetime


class AssignmentCreateRequest(BaseModel):
    household_reference_id: UUID
    field_worker_id: UUID


class AssignmentReassignRequest(BaseModel):
    new_field_worker_id: UUID


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    household_reference_id: UUID
    reference_code: str | None = None
    booth_id: UUID
    booth_code: str | None = None
    booth_short: str | None = None
    elector_id: UUID | None = None
    elector_serial: int | None = None
    elector_name: str | None = None
    elector_address: str | None = None
    short_address: str | None = None
    field_worker_id: UUID
    field_worker_name: str | None = None
    assigned_by: UUID
    status: str
    valid_from: datetime
    valid_to: datetime | None
    created_at: datetime
    updated_at: datetime
    consent_outcome: str | None = None
    visit1_status: str | None = None
    visit2_status: str | None = None


class StartInterviewRequest(BaseModel):
    booth_id: UUID
    elector_id: UUID | None = None
    is_synthetic: bool = True


class ElectorAvailabilityUpdateRequest(BaseModel):
    availability_status: Literal["available", "not_available"]


class BoothElectorRowOut(BaseModel):
    elector_id: UUID
    booth_id: UUID
    booth_code: str
    booth_short: str = "N/A"
    serial_number: int
    full_name: str
    relative_name: str | None = None
    relative_type: str | None = None
    house_no: str | None = None
    address: str
    short_address: str = "N/A"
    age: int | None = None
    gender: str | None = None
    epic_no: str | None = None
    availability_status: Literal["available", "not_available"]
    is_synthetic: bool
    assignment_id: UUID | None = None
    reference_code: str | None = None
    consent_status: Literal["granted", "declined", "pending"] = "pending"
    visit_1_status: Literal["not_started", "draft", "submitted"] = "not_started"
    visit_2_status: Literal["not_started", "draft", "submitted"] = "not_started"
    checkin_status: Literal[
        "not_started",
        "draft",
        "visit_1_completed",
        "visit_2_completed",
        "completed",
        "declined",
        "not_available",
    ]
    last_updated_at: datetime | None = None


class BoothElectorListOut(BaseModel):
    booth_id: UUID
    booth_code: str
    booth_name: str
    booth_short: str = "N/A"
    constituency_code: str
    constituency_name: str
    total_electors: int
    completed_count: int
    visit_1_completed_count: int
    draft_count: int
    pending_count: int
    declined_count: int
    not_available_count: int
    not_started_count: int
    items: list[BoothElectorRowOut]
    total: int
    limit: int
    offset: int


class ActiveQuestionnaireBriefOut(BaseModel):
    id: UUID
    code: str
    version_number: int
    title: str
    workflow_mode: Literal["single_visit", "two_visit"] = "two_visit"
    visit_count: Literal[1, 2] = 2
    requires_visit_2: bool = True


class SurveyorBoothSummaryOut(BaseModel):
    booth_id: UUID
    booth_code: str
    booth_name: str
    booth_short: str = "N/A"
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    source_reference: str | None = None
    booth_status: str
    active_questionnaire: ActiveQuestionnaireBriefOut | None = None
    assignment_status: str
    total_electors: int = 0
    completed_electors: int = 0
    total_interviews: int
    submitted_visits: int
    completed_workflows: int
    pending_workflows: int
    draft_visits: int
    declined_consents: int
    last_activity_at: datetime | None = None


class SurveyorDraftItemOut(BaseModel):
    visit_id: UUID
    assignment_id: UUID
    reference_code: str
    elector_name: str | None = None
    short_address: str | None = None
    booth_id: UUID
    booth_code: str
    booth_name: str
    booth_short: str = "N/A"
    survey_version_id: UUID
    survey_title: str
    survey_version_number: int
    visit_number: int
    answered_count: int
    total_questions: int
    version_lock: int
    last_saved_at: datetime


class SurveyorFollowupItemOut(BaseModel):
    assignment_id: UUID
    reference_code: str
    elector_name: str | None = None
    short_address: str | None = None
    booth_id: UUID
    booth_code: str
    booth_name: str
    booth_short: str = "N/A"
    visit1_submitted_at: datetime | None = None


class SurveyorDashboardOut(BaseModel):
    generated_at: datetime
    last_sync_at: datetime | None = None
    constituencies: list[dict[str, str]]
    active_questionnaire: ActiveQuestionnaireBriefOut | None = None
    assigned_booths_count: int
    interviews_started: int
    interviews_completed: int
    submitted_visits: int
    draft_interviews: int
    visit_1_pending: int
    visit_2_pending: int
    declined_consents: int
    failed_submissions_count: int
    booths: list[SurveyorBoothSummaryOut]
    drafts: list[SurveyorDraftItemOut]
    visit_2_followups: list[SurveyorFollowupItemOut]
