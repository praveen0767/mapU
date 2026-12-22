from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

SummaryStatus = Literal["draft", "in_review", "published", "archived"]


class ResearchSummaryCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=240)
    constituency_id: UUID | None = None
    geographic_scope: str = Field(min_length=2, max_length=200)
    reporting_period: str = Field(min_length=2, max_length=120)
    findings: str = Field(min_length=10, max_length=10000)
    methodology: str = Field(min_length=5, max_length=5000)
    source_references: str = Field(min_length=3, max_length=4000)
    preparation_date: date


class ResearchSummaryUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=240)
    constituency_id: UUID | None = None
    geographic_scope: str | None = Field(default=None, min_length=2, max_length=200)
    reporting_period: str | None = Field(default=None, min_length=2, max_length=120)
    findings: str | None = Field(default=None, min_length=10, max_length=10000)
    methodology: str | None = Field(default=None, min_length=5, max_length=5000)
    source_references: str | None = Field(default=None, min_length=3, max_length=4000)
    preparation_date: date | None = None


class ResearchSummaryReviewRequest(BaseModel):
    decision: Literal["approve_publish", "request_changes"]
    review_notes: str | None = Field(default=None, max_length=2000)


class ResearchSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    constituency_id: UUID | None
    geographic_scope: str
    reporting_period: str
    findings: str
    methodology: str
    source_references: str
    preparation_date: date
    status: SummaryStatus
    author_id: UUID
    author_name: str | None = None
    reviewer_id: UUID | None = None
    reviewer_name: str | None = None
    review_notes: str | None = None
    submitted_for_review_at: datetime | None = None
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class PublishedResearchSummaryOut(BaseModel):
    """Candidate-safe read-only projection: omits internal review_notes and draft metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    constituency_id: UUID | None
    geographic_scope: str
    reporting_period: str
    findings: str
    methodology: str
    source_references: str
    preparation_date: date
    published_at: datetime | None = None
