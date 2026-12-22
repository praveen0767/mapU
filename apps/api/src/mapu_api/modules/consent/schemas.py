from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ConsentVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version: str
    locale: str
    title: str
    notice_text: str
    content_hash: str
    approved_at: datetime


class ConsentRecordRequest(BaseModel):
    assignment_id: UUID
    consent_version_id: UUID
    outcome: Literal["granted", "declined"]


class ConsentRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    assignment_id: UUID
    household_reference_id: UUID
    consent_version_id: UUID
    outcome: str
    recorded_at: datetime
