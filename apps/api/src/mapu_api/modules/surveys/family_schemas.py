from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

ColourGrade = Literal["green", "yellow", "red", "not_recorded"]
HouseholdMatchType = Literal["STRONG_ROLL_RELATIONSHIP_MATCH", "POSSIBLE_SAME_HOUSEHOLD"]


class HouseholdSuggestionOut(BaseModel):
    elector_id: UUID
    full_name: str
    relative_name: str | None = None
    serial_number: int
    booth_id: UUID
    booth_code: str
    booth_short: str
    house_no: str | None = None
    section_name: str | None = None
    short_address: str = "N/A"
    match_type: HouseholdMatchType
    match_reasons: list[str]
    already_submitted: bool = False
    is_different_booth: bool = False


class ElectorSearchItemOut(BaseModel):
    elector_id: UUID
    booth_id: UUID
    booth_code: str
    booth_name: str
    booth_short: str
    serial_number: int
    full_name: str
    relative_name: str | None = None
    house_no: str | None = None
    short_address: str = "N/A"
    epic_no: str | None = None
    age: int | None = None
    gender: str | None = None
    submitted_conflict: bool = False
    submitted_visit_id: UUID | None = None


class FamilyMemberIn(BaseModel):
    elector_id: UUID
    is_primary: bool = False
    consent_granted: bool = False
    consented_at: datetime | None = None
    family_connection: str | None = Field(default=None, max_length=64)
    colour_grade: ColourGrade = "not_recorded"
    personal_issue: str | None = Field(default=None, max_length=2000)
    personal_issue_category: str | None = Field(default=None, max_length=120)
    follow_up_priority: str | None = Field(default=None, max_length=24)
    remarks: str | None = Field(default=None, max_length=2000)
    response_status: str | None = Field(default=None, max_length=32)


class FamilyAnswerIn(BaseModel):
    question_id: UUID
    elector_id: UUID | None = None
    option_ids: list[UUID] = Field(default_factory=list)
    yes_no_value: bool | None = None
    numeric_value: Decimal | None = None
    text_value: str | None = Field(default=None, max_length=2000)


class FamilyAnswerOut(BaseModel):
    question_id: UUID
    elector_id: UUID | None = None
    option_ids: list[UUID] = Field(default_factory=list)
    yes_no_value: bool | None = None
    numeric_value: Decimal | None = None
    text_value: str | None = None


class SharedBoothIssuesIn(BaseModel):
    categories: list[str] = Field(default_factory=list, max_length=20)
    notes: str | None = Field(default=None, max_length=2000)


class FamilyFeedbackIn(BaseModel):
    comments: str | None = Field(default=None, max_length=2000)
    suggestions: str | None = Field(default=None, max_length=2000)
    follow_up_consent: bool = False
    contact_phone: str | None = Field(default=None, max_length=32)


class FamilyInterviewStartRequest(BaseModel):
    primary_elector_id: UUID
    booth_id: UUID | None = None
    survey_version_id: UUID | None = None
    consent_granted: bool = False


class FamilyMembersSaveRequest(BaseModel):
    version_lock: int = Field(ge=1)
    members: list[FamilyMemberIn] = Field(min_length=1)
    answers: list[FamilyAnswerIn] = Field(default_factory=list)
    shared_booth_issues: SharedBoothIssuesIn = Field(default_factory=SharedBoothIssuesIn)
    family_feedback: FamilyFeedbackIn = Field(default_factory=FamilyFeedbackIn)
    respondent_name: str | None = Field(default=None, max_length=200)
    respondent_name_consent: bool = False
    submit: bool = False


class FamilyMemberOut(BaseModel):
    id: UUID
    elector_id: UUID
    booth_id: UUID
    booth_code: str
    booth_short: str
    serial_number: int
    full_name: str
    relative_name: str | None = None
    short_address: str = "N/A"
    is_primary: bool
    consent_granted: bool = False
    consented_at: datetime | None = None
    family_connection: str | None = None
    colour_grade: ColourGrade
    personal_issue: str | None = None
    personal_issue_category: str | None = None
    follow_up_priority: str | None = None
    remarks: str | None = None
    response_status: str | None = None
    submitted_conflict: bool = False


class FamilySurveyDetailOut(BaseModel):
    visit_id: UUID
    assignment_id: UUID
    household_reference_id: UUID
    reference_code: str | None = None
    booth_id: UUID
    booth_code: str
    booth_name: str
    booth_short: str
    survey_version_id: UUID
    status: Literal["draft", "submitted"]
    version_lock: int
    consented_at: datetime
    last_saved_at: datetime
    submitted_at: datetime | None = None
    respondent_name: str | None = None
    respondent_name_consent_at: datetime | None = None
    members: list[FamilyMemberOut]
    answers: list[FamilyAnswerOut] = Field(default_factory=list)
    shared_booth_issues: SharedBoothIssuesIn
    family_feedback: FamilyFeedbackIn


class FamilySurveySummaryOut(BaseModel):
    visit_id: UUID
    reference_code: str | None = None
    booth_id: UUID
    booth_code: str
    booth_short: str
    status: Literal["draft", "submitted"]
    primary_voter_name: str | None = None
    primary_serial_number: int | None = None
    member_count: int
    last_saved_at: datetime
    submitted_at: datetime | None = None


class FamilySurveyReportRowOut(BaseModel):
    visit_id: UUID
    booth_id: UUID
    booth_code: str
    booth_short: str
    member_booth_id: UUID
    member_booth_code: str
    surveyor_id: UUID
    surveyor_name: str
    survey_date_ist: date
    submission_status: Literal["draft", "submitted"]
    primary_voter_name: str
    voter_name: str
    serial_number: int
    family_connection: str | None = None
    colour_grade: ColourGrade
    follow_up_priority: str | None = None
    personal_issue_category: str | None = None
    personal_issue: str | None = None
    response_status: str | None = None
    remarks: str | None = None
    questionnaire_answers: str | None = None
    shared_booth_issues: str | None = None
    family_feedback: str | None = None
    consent_status: str


class FamilySurveyReportOut(BaseModel):
    total_rows: int
    total_families: int
    rows: list[FamilySurveyReportRowOut]
