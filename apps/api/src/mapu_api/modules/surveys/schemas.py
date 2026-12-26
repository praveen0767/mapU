from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AnswerIn(BaseModel):
    question_id: UUID
    option_ids: list[UUID] = []
    yes_no_value: bool | None = None
    numeric_value: Decimal | None = None
    text_value: str | None = Field(default=None, max_length=2000)


class VisitEvidencePhotoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    visit_id: UUID
    purpose_acknowledged: bool
    original_filename: str
    mime_type: str
    file_size_bytes: int
    sha256: str
    exif_stripped: bool
    created_at: datetime
    access_url: str | None = None


class AnswerOut(BaseModel):
    question_id: UUID
    option_ids: list[UUID] = []
    yes_no_value: bool | None = None
    numeric_value: Decimal | None = None
    text_value: str | None = None


class VisitStartRequest(BaseModel):
    assignment_id: UUID
    visit_number: Literal[1, 2]
    survey_version_id: UUID | None = None


class VisitDraftSaveRequest(BaseModel):
    version_lock: int = Field(ge=1)
    answers: list[AnswerIn]
    respondent_name: str | None = Field(default=None, max_length=200)
    respondent_name_consent: bool = False


class VisitSubmitRequest(BaseModel):
    version_lock: int | None = Field(default=None, ge=1)
    answers: list[AnswerIn] | None = None
    respondent_name: str | None = Field(default=None, max_length=200)
    respondent_name_consent: bool = False


class VisitDetailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    household_reference_id: UUID
    reference_code: str | None = None
    booth_id: UUID | None = None
    booth_code: str | None = None
    booth_name: str | None = None
    booth_short: str | None = None
    elector_id: UUID | None = None
    elector_serial: int | None = None
    elector_name: str | None = None
    elector_address: str | None = None
    short_address: str | None = None
    assignment_id: UUID
    survey_version_id: UUID
    consent_version_id: UUID
    respondent_name: str | None = None
    respondent_name_consent_at: datetime | None = None
    visit_number: int
    status: str
    version_lock: int
    consented_at: datetime
    started_at: datetime
    last_saved_at: datetime
    submitted_at: datetime | None
    answers: list[AnswerOut] = []
    workflow_mode: Literal["single_visit", "two_visit"] = "two_visit"
    visit_count: Literal[1, 2] = 2
    requires_visit_2: bool = True


class VisitSubmitReceiptOut(BaseModel):
    visit_id: UUID
    household_reference_id: UUID
    visit_number: int
    status: str
    survey_version_id: UUID
    submitted_at: datetime
    workflow_mode: Literal["single_visit", "two_visit"] = "two_visit"
    visit_count: Literal[1, 2] = 2
    requires_visit_2: bool = True
    assignment_completed: bool = False


class SubmissionSummaryOut(BaseModel):
    visit_id: UUID
    household_reference_id: UUID
    reference_code: str
    booth_id: UUID
    booth_code: str
    assignment_id: UUID
    field_worker_id: UUID
    survey_version_id: UUID
    survey_title: str
    survey_version_number: int
    visit_number: int
    status: str
    started_at: datetime
    last_saved_at: datetime
    submitted_at: datetime | None
    next_action: str
    workflow_mode: Literal["single_visit", "two_visit"] = "two_visit"
    requires_visit_2: bool = True
    elector_name: str | None = None
    short_address: str | None = None


class PublishedQuestionnaireRefOut(BaseModel):
    id: UUID
    code: str
    version_number: int
    title: str
    status: str
    published_at: datetime | None


class OperationsBoothAggregateOut(BaseModel):
    booth_id: UUID
    booth_code: str
    booth_name: str
    constituency_code: str
    total_assigned: int
    submitted_visits: int
    draft_visits: int
    visit_1_submitted: int
    visit_2_submitted: int
    consent_granted: int
    consent_declined: int
    submitted_responses: int
    last_activity_at: datetime | None = None


class OperationsSummaryOut(BaseModel):
    generated_at: datetime
    published_questionnaires_count: int
    published_questionnaires: list[PublishedQuestionnaireRefOut]
    total_assigned_visits: int
    pending_assignments: int
    in_progress_assignments: int
    completed_assignments: int
    declined_assignments: int
    submitted_visits: int
    draft_visits: int
    pending_visits: int
    visit_1_submitted: int
    visit_1_draft: int
    visit_1_completion_pct: float | None
    visit_2_submitted: int
    visit_2_draft: int
    visit_2_completion_pct: float | None
    submitted_responses: int
    draft_responses: int
    consent_granted: int
    consent_declined: int
    consent_total: int
    consent_acceptance_pct: float | None
    failed_or_rejected_events_30d: int
    synthetic_submissions_count: int
    data_freshness_at: datetime | None
    data_quality_warnings: list[str]
    booth_aggregates: list[OperationsBoothAggregateOut] = []
    active_workflow_mode: Literal["single_visit", "two_visit"] = "two_visit"


class OperationsSubmissionItemOut(BaseModel):
    visit_id: UUID
    household_reference_id: UUID
    reference_code: str
    is_synthetic: bool
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    booth_id: UUID
    booth_code: str
    booth_name: str
    booth_short: str = "N/A"
    elector_name: str | None = None
    respondent_name: str | None = None
    short_address: str | None = None
    assignment_id: UUID
    assignment_status: str
    survey_version_id: UUID
    survey_code: str
    survey_title: str
    survey_version_number: int
    visit_number: int
    status: str
    review_status: str
    consent_outcome: str
    consent_version: str
    consented_at: datetime
    response_count: int
    started_at: datetime
    last_saved_at: datetime
    submitted_at: datetime | None


class OperationsSubmissionListOut(BaseModel):
    items: list[OperationsSubmissionItemOut]
    total: int
    limit: int
    offset: int


class OperationsAnswerItemOut(BaseModel):
    question_id: UUID
    question_key: str
    prompt_text: str
    question_type: str
    visit_stage: str
    display_order: int
    is_required: bool
    selected_option_labels: list[str] = []
    yes_no_value: bool | None = None
    numeric_value: Decimal | None = None
    text_value: str | None = None


class OperationsAuditItemOut(BaseModel):
    id: UUID
    action: str
    target_type: str
    target_id: UUID | None
    outcome: str
    request_id: str | None
    created_at: datetime


class OperationsSubmissionDetailOut(BaseModel):
    visit_id: UUID
    household_reference_id: UUID
    reference_code: str
    is_synthetic: bool
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    booth_id: UUID
    booth_code: str
    booth_name: str
    booth_short: str = "N/A"
    elector_name: str | None = None
    respondent_name: str | None = None
    short_address: str | None = None
    assignment_id: UUID
    assignment_status: str
    survey_version_id: UUID
    survey_code: str
    survey_title: str
    survey_version_number: int
    visit_number: int
    status: str
    review_status: str
    version_lock: int
    idempotency_key_present: bool
    consent_outcome: str
    consent_version: str
    consented_at: datetime
    started_at: datetime
    last_saved_at: datetime
    submitted_at: datetime | None
    validation_status: str
    answered_count: int
    required_count: int
    answers: list[OperationsAnswerItemOut]
    audit_history: list[OperationsAuditItemOut]


CompletionState = Literal[
    "NOT_STARTED",
    "CONSENT_DECLINED",
    "CONSENT_GRANTED",
    "IN_PROGRESS",
    "DRAFT",
    "VISIT_1_SUBMITTED",
    "VISIT_2_PENDING",
    "COMPLETED",
    "VALIDATION_FAILED",
]


class VerifiedElectorSummaryRefOut(BaseModel):
    roll_year: int
    roll_type: str
    total_electors: int
    male_electors: int
    female_electors: int
    third_gender_electors: int
    publisher: str
    verification_status: str


class ConstituencyOperationsOverviewOut(BaseModel):
    generated_at: datetime
    constituency_id: UUID | None = None
    constituency_code: str | None = None
    constituency_name: str | None = None
    state_name: str
    registered_booths: int
    assigned_booths: int
    unassigned_booths: int
    booths_with_activity: int
    interviews_started: int
    submitted_interviews: int
    draft_interviews: int
    consent_declined_sessions: int
    completed_interviews: int
    visit_1_submitted: int
    visit_1_completion_pct: float | None
    visit_2_submitted: int
    visit_2_completion_pct: float | None
    overall_operational_coverage_pct: float | None
    verified_elector_summary: VerifiedElectorSummaryRefOut | None = None
    data_freshness_at: datetime | None = None
    active_workflow_mode: Literal["single_visit", "two_visit"] = "two_visit"


class BoothOperationRowOut(BaseModel):
    booth_id: UUID
    booth_code: str
    booth_name: str
    booth_short: str = "N/A"
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    state_name: str
    status: str
    assigned_surveyors: list[str] = []
    assigned_surveyor_count: int = 0
    total_electors: int = 0
    pending_electors: int = 0
    not_available_electors: int = 0
    interview_count: int
    submitted_interviews: int
    draft_interviews: int
    consent_granted: int
    consent_declined: int
    completed_interviews: int
    visit_1_submitted: int
    visit_1_draft: int
    visit_1_status: str
    visit_2_submitted: int
    visit_2_draft: int
    visit_2_status: str
    completion_state: CompletionState
    metadata_verification: Literal["VERIFIED", "SYNTHETIC", "UNVERIFIED"]
    source_reference: str | None = None
    coordinate_availability: Literal["AVAILABLE", "UNAVAILABLE"] = "UNAVAILABLE"
    last_activity_at: datetime | None = None


class BoothOperationsRegistryOut(BaseModel):
    overview: ConstituencyOperationsOverviewOut
    items: list[BoothOperationRowOut]
    total: int
    limit: int
    offset: int


class BoothInterviewItemOut(BaseModel):
    assignment_id: UUID
    household_reference_id: UUID
    reference_code: str
    elector_id: UUID | None = None
    elector_serial: int | None = None
    elector_name: str | None = None
    elector_address: str | None = None
    short_address: str | None = None
    is_synthetic: bool
    assignment_status: str
    questionnaire_code: str | None = None
    questionnaire_title: str | None = None
    questionnaire_version: int | None = None
    consent_status: Literal["granted", "declined", "pending"]
    consent_recorded_at: datetime | None = None
    visit_1_id: UUID | None = None
    visit_1_state: Literal["NOT_STARTED", "DRAFT", "SUBMITTED"]
    visit_2_id: UUID | None = None
    visit_2_state: Literal["NOT_STARTED", "DRAFT", "SUBMITTED"]
    submission_status: str
    completion_state: CompletionState
    latest_visit_id: UUID | None = None
    submitted_at: datetime | None = None
    last_activity_at: datetime


class BoothOperationAnalyticsOut(BaseModel):
    started: int
    submitted: int
    pending: int
    declined: int
    draft: int
    completed: int
    visit_1_submitted: int
    visit_2_submitted: int
    visit_1_completion_pct: float | None
    visit_2_completion_pct: float | None


class BoothOperationDetailOut(BaseModel):
    booth_id: UUID
    booth_code: str
    booth_name: str
    booth_short: str = "N/A"
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    state_name: str
    status: str
    source_reference: str | None = None
    metadata_verification: Literal["VERIFIED", "SYNTHETIC", "UNVERIFIED"]
    geography_verification: str
    coordinate_availability: Literal["AVAILABLE", "UNAVAILABLE"] = "UNAVAILABLE"
    assigned_surveyors: list[str] = []
    assigned_surveyor_count: int = 0
    completion_state: CompletionState
    last_activity_at: datetime | None = None
    analytics: BoothOperationAnalyticsOut
    interviews: list[BoothInterviewItemOut]


class InterviewVisitDetailOut(BaseModel):
    visit_id: UUID
    visit_number: int
    status: str
    survey_version_id: UUID
    survey_code: str
    survey_title: str
    survey_version_number: int
    version_lock: int
    idempotency_key_present: bool
    started_at: datetime
    last_saved_at: datetime
    submitted_at: datetime | None
    validation_status: str
    answered_count: int
    required_count: int
    answers: list[OperationsAnswerItemOut]


class InterviewOperationDetailOut(BaseModel):
    assignment_id: UUID
    household_reference_id: UUID
    reference_code: str
    elector_id: UUID | None = None
    elector_serial: int | None = None
    elector_name: str | None = None
    elector_address: str | None = None
    short_address: str | None = None
    is_synthetic: bool
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    state_name: str
    booth_id: UUID
    booth_code: str
    booth_name: str
    booth_short: str = "N/A"
    assignment_status: str
    completion_state: CompletionState
    consent_status: Literal["granted", "declined", "pending"]
    consent_version: str | None = None
    consent_recorded_at: datetime | None = None
    latest_submitted_at: datetime | None = None
    visits: list[InterviewVisitDetailOut]
    audit_history: list[OperationsAuditItemOut]
