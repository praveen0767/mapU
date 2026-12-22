from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    description: str
    permissions: list[str] = []


class UserRoleAssignRequest(BaseModel):
    role_code: str = Field(min_length=2, max_length=32)


class UserRoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    role_code: str
    assigned_by: UUID | None
    created_at: datetime
    revoked_at: datetime | None


class GeographicScopeGrantRequest(BaseModel):
    constituency_id: UUID
    booth_id: UUID | None = None
    expires_at: datetime | None = None


class GeographicScopeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    constituency_id: UUID
    booth_id: UUID | None
    granted_by: UUID | None
    created_at: datetime
    expires_at: datetime | None
