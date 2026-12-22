from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ConstituencyCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=200)
    status: Literal["active", "inactive"] = "active"
    source_reference: str | None = Field(default=None, max_length=500)


class ConstituencyUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    status: Literal["active", "inactive"] | None = None
    source_reference: str | None = Field(default=None, max_length=500)


class ConstituencyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    status: str
    source_reference: str | None
    created_at: datetime
    updated_at: datetime


class BoothCreateRequest(BaseModel):
    constituency_id: UUID
    code: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=2, max_length=200)
    status: Literal["active", "inactive"] = "active"
    source_reference: str | None = Field(default=None, max_length=500)


class BoothUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=200)
    status: Literal["active", "inactive"] | None = None
    source_reference: str | None = Field(default=None, max_length=500)


class BoothOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    constituency_id: UUID
    code: str
    display_name: str
    status: str
    source_reference: str | None
    created_at: datetime
    updated_at: datetime


class CadreMemberOut(BaseModel):
    id: UUID
    constituency_id: UUID
    constituency_code: str
    booth_id: UUID
    booth_code: str
    booth_number: int
    booth_name: str
    booth_short: str
    serial_number: int
    full_name: str
    village: str
    phone_number: str
    source_reference: str | None = None
    updated_at: datetime


class CadreDirectoryOut(BaseModel):
    items: list[CadreMemberOut]
    total: int
    limit: int
    offset: int
    villages: list[str]
    booths: list[dict[str, str]]
