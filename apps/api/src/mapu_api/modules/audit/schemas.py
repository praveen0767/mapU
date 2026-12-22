from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_user_id: UUID | None
    action: str
    target_type: str
    target_id: UUID | None
    outcome: str
    request_id: str | None
    occurred_at: datetime


class AuditEventListOut(BaseModel):
    items: list[AuditEventOut]
    total: int
    limit: int
    offset: int
