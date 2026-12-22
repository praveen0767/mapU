from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

QuestionType = Literal[
    "single_choice",
    "multiple_choice",
    "yes_no",
    "numeric",
    "short_structured",
]
VisitStage = Literal["visit_1", "visit_2", "both"]


class QuestionOptionIn(BaseModel):
    option_code: str = Field(min_length=1, max_length=64)
    option_label: str = Field(min_length=1, max_length=240)
    display_order: int = Field(ge=1)


class QuestionOptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    option_code: str
    option_label: str
    display_order: int


class QuestionIn(BaseModel):
    question_key: str = Field(min_length=1, max_length=64)
    prompt_text: str = Field(min_length=2, max_length=500)
    question_type: QuestionType
    visit_stage: VisitStage = "visit_1"
    display_order: int = Field(ge=1)
    is_required: bool = True
    validation_rules: dict[str, Any] | None = None
    options: list[QuestionOptionIn] = []


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    question_key: str
    prompt_text: str
    question_type: str
    visit_stage: str
    display_order: int
    is_required: bool
    validation_rules: dict[str, Any] | None
    options: list[QuestionOptionOut] = []


class SurveyVersionCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=500)
    questions: list[QuestionIn] = []


class SurveyVersionUpdateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=500)
    questions: list[QuestionIn] = []


class WorkflowConfigOut(BaseModel):
    workflow_mode: Literal["single_visit", "two_visit"]
    visit_count: Literal[1, 2]
    active_visit_stage: Literal["visit_1"] = "visit_1"
    required_visit_stages: list[str]
    requires_visit_2: bool
    final_submission_stage: Literal["visit_1", "visit_2"]


class SurveyVersionSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    version_number: int
    title: str
    description: str | None
    status: str
    created_by: UUID
    submitted_for_review_at: datetime | None
    published_by: UUID | None
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    question_count: int = 0
    workflow: WorkflowConfigOut | None = None


class SurveyVersionDetailOut(SurveyVersionSummaryOut):
    questions: list[QuestionOut] = []


class QuestionnaireValidationOut(BaseModel):
    valid: bool
    errors: list[str] = []
    warnings: list[str] = []
