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
    relative_type: str | None = None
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
    house_no: str | None = None
    relative_name: str | None = None
    relative_type: str | None = None
    serial_number: int
    family_connection: str | None = None
    colour_grade: ColourGrade
    first_priority: str | None = None
    issue_reported: str | None = None
    follow_up_priority: str | None = None
    personal_issue_category: str | None = None
    personal_issue: str | None = None
    response_status: str | None = None
    remarks: str | None = None
    questionnaire_answers: str | None = None
    shared_booth_issues: str | None = None
    family_feedback: str | None = None
    consent_status: str
    is_propagated: bool = False
    response_source: str = "Original Interview"
    source_visit_id: UUID | None = None
    interviewed_voter_id: UUID | None = None
    interviewed_voter_name: str | None = None
    interviewed_voter_serial: int | None = None
    household_reference_id: UUID | None = None
    mapping_verification_status: str = "interviewed"


class HouseholdAuditRowOut(BaseModel):
    booth_code: str
    house_no: str | None = None
    household_reference_id: UUID | None = None
    voter_name: str
    serial_number: int
    relationship: str | None = None
    interviewed_member: str
    source_visit_id: UUID | None = None
    response_source: str
    propagation_status: str
    mapping_verification_status: str
    exported_member_id: UUID
    interviewed_voter_id: UUID | None = None
    interviewed_voter_serial: int | None = None


class DataQualitySummaryOut(BaseModel):
    total_submitted_interviews: int = 0
    total_unique_households_interviewed: int = 0
    total_voter_rows_exported: int = 0
    total_household_propagated_rows: int = 0
    missing_colour_responses: int = 0
    missing_first_priority_responses: int = 0
    missing_issue_responses: int = 0
    unmapped_voters: int = 0
    ambiguous_household_mappings: int = 0
    consent_excluded_records: int = 0


class BoothPreferenceSummaryRowOut(BaseModel):
    booth_code: str
    response_option: str
    response_count: int


class FamilySurveyReportOut(BaseModel):
    total_rows: int
    total_families: int
    rows: list[FamilySurveyReportRowOut]
    audit_rows: list[HouseholdAuditRowOut] = Field(default_factory=list)
    data_quality: DataQualitySummaryOut = Field(default_factory=DataQualitySummaryOut)
    preference_summary: list[BoothPreferenceSummaryRowOut] = Field(default_factory=list)


EvidenceCategory = Literal[
    "STRONG_SOURCE_MATCH",
    "SUPPORTED_HOUSEHOLD_MATCH",
    "POSSIBLE_MATCH",
    "UNVERIFIED_HOUSEHOLD_MEMBER",
]
RelationshipVerificationStatus = Literal[
    "unverified", "confirmed", "corrected", "dismissed", "revoked"
]
ConfirmedRelationshipType = Literal[
    "father",
    "mother",
    "husband",
    "wife",
    "son",
    "daughter",
    "brother",
    "sister",
    "other_relative",
    "unrelated_household_member",
    "not_sure",
]
ProposedRelationshipType = Literal[
    "wife",
    "husband",
    "possible_spouse",
    "son",
    "daughter",
    "possible_child",
    "father",
    "mother",
    "possible_parent",
    "brother",
    "sister",
    "possible_sibling",
    "possible_relative",
    "household_member",
]


class FamilyMapCandidateOut(BaseModel):
    elector_id: UUID
    full_name: str
    relative_name: str | None = None
    relative_type: str | None = None
    gender: str | None = None
    age: int | None = None
    serial_number: int
    booth_id: UUID
    booth_code: str
    booth_short: str
    house_no: str | None = None
    section_name: str | None = None
    short_address: str = "N/A"
    proposed_relationship: ProposedRelationshipType
    relationship_label: str
    evidence_category: EvidenceCategory
    evidence_explanation: str
    match_reasons: list[str]
    via_elector_id: UUID | None = None
    via_name: str | None = None
    already_submitted: bool = False
    is_different_booth: bool = False
    verification_id: UUID | None = None
    verification_status: RelationshipVerificationStatus = "unverified"
    confirmed_relationship: ConfirmedRelationshipType | None = None
    verified_at: datetime | None = None


class FamilyMapPrimaryOut(BaseModel):
    elector_id: UUID
    full_name: str
    relative_name: str | None = None
    relative_type: str | None = None
    gender: str | None = None
    age: int | None = None
    serial_number: int
    booth_id: UUID
    booth_code: str
    booth_short: str
    house_no: str | None = None
    section_name: str | None = None
    short_address: str = "N/A"


TreeNodeType = Literal[
    "root",
    "spouse",
    "parent",
    "child",
    "sibling",
    "extended",
    "household_resident",
]


class FamilyTreeNodeOut(BaseModel):
    elector_id: UUID
    full_name: str
    relative_name: str | None = None
    relative_type: str | None = None
    gender: str | None = None
    age: int | None = None
    booth_id: UUID
    booth_code: str
    booth_short: str
    serial_number: int
    house_no: str | None = None
    section_name: str | None = None
    short_address: str = "N/A"
    node_type: TreeNodeType
    proposed_relationship: str
    relationship_label: str
    evidence_category: EvidenceCategory
    evidence_explanation: str
    verification_status: RelationshipVerificationStatus = "unverified"
    confirmed_relationship: ConfirmedRelationshipType | None = None
    verification_id: UUID | None = None
    already_submitted: bool = False
    is_different_booth: bool = False
    depth: int
    discovery_path: list[UUID] = Field(default_factory=list)


class FamilyTreeEdgeOut(BaseModel):
    source_elector_id: UUID
    target_elector_id: UUID
    proposed_relationship: str
    relationship_label: str
    evidence_category: EvidenceCategory
    evidence_explanation: str
    is_direct_relationship: bool
    discovery_depth: int
    verification_status: RelationshipVerificationStatus = "unverified"


class FamilyTreeOut(BaseModel):
    root_elector_id: UUID
    nodes: list[FamilyTreeNodeOut] = Field(default_factory=list)
    edges: list[FamilyTreeEdgeOut] = Field(default_factory=list)
    total_nodes: int = 0
    total_edges: int = 0
    direct_relationship_count: int = 0
    indirect_relationship_count: int = 0
    household_resident_count: int = 0
    cross_booth_count: int = 0
    authorized_booth_count: int = 0
    discovery_depth: int = 3
    has_more: bool = False


class FamilyMapOut(BaseModel):
    primary: FamilyMapPrimaryOut
    possible_spouses: list[FamilyMapCandidateOut] = Field(default_factory=list)
    possible_children: list[FamilyMapCandidateOut] = Field(default_factory=list)
    possible_parents: list[FamilyMapCandidateOut] = Field(default_factory=list)
    other_supported_relationships: list[FamilyMapCandidateOut] = Field(default_factory=list)
    household_residents: list[FamilyMapCandidateOut] = Field(default_factory=list)
    tree: FamilyTreeOut | None = None
    dismissed_count: int = 0
    total_candidates: int = 0
    cross_booth_count: int = 0
    authorized_booth_count: int = 0
    has_more: bool = False


class RelationshipVerifyRequest(BaseModel):
    candidate_elector_id: UUID
    action: Literal["confirm", "correct", "dismiss"]
    proposed_relationship: str = Field(max_length=40)
    confirmed_relationship: ConfirmedRelationshipType | None = None
    evidence_category: EvidenceCategory = "POSSIBLE_MATCH"
    evidence_source: str = Field(default="electoral_roll", max_length=120)
    audit_notes: str | None = Field(default=None, max_length=500)


class RelationshipVerificationOut(BaseModel):
    id: UUID
    person_a_elector_id: UUID
    person_b_elector_id: UUID
    proposed_relationship: str
    confirmed_relationship: str | None = None
    verification_status: RelationshipVerificationStatus
    evidence_category: EvidenceCategory
    evidence_source: str
    verification_method: str
    verified_by_user_id: UUID
    verified_at: datetime
    revoked_at: datetime | None = None
    audit_notes: str | None = None
