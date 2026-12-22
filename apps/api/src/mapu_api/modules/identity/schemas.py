from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LoginRequest(BaseModel):
    email: str | None = Field(default=None, min_length=2, max_length=320)
    identifier: str | None = Field(default=None, min_length=2, max_length=320)
    password: str = Field(min_length=1, max_length=256)
    device_label: str | None = Field(default=None, max_length=160)

    @model_validator(mode="after")
    def _validate_identifier(self) -> "LoginRequest":
        ident = (self.identifier or self.email or "").strip()
        if len(ident) < 2:
            raise ValueError("Login ID or email is required.")
        self.identifier = ident
        return self


class MfaVerifyRequest(BaseModel):
    code: str = Field(min_length=6, max_length=12)


class MfaEnrollResponse(BaseModel):
    provisioning_uri: str
    secret_preview: str


class MfaConfirmRequest(BaseModel):
    code: str = Field(min_length=6, max_length=12)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=10, max_length=256)


class AdminResetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=10, max_length=256)


class ScopeSummaryOut(BaseModel):
    id: UUID
    constituency_id: UUID
    booth_id: UUID | None
    expires_at: datetime | None


class PrincipalOut(BaseModel):
    id: UUID
    email: str | None = None
    username: str | None = None
    display_name: str
    status: str
    must_change_password: bool = False
    roles: list[str]
    permissions: list[str]
    scopes: list[ScopeSummaryOut]
    mfa_enabled: bool
    mfa_verified: bool


class LoginResponse(BaseModel):
    mfa_required: bool
    user: PrincipalOut


class SessionOut(BaseModel):
    session_id: UUID
    expires_at: datetime
    mfa_verified: bool
    user: PrincipalOut


class UserCreateRequest(BaseModel):
    email: str | None = Field(default=None, min_length=3, max_length=320)
    username: str | None = Field(default=None, min_length=2, max_length=160)
    display_name: str = Field(min_length=1, max_length=160)
    contact_phone: str | None = Field(default=None, max_length=32)
    password: str | None = Field(default=None, min_length=10, max_length=256)
    must_change_password: bool = False
    status: Literal["pending", "active"] = "active"


class UserUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    contact_phone: str | None = Field(default=None, max_length=32)
    status: Literal["pending", "active", "deactivated"] | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str | None = None
    username: str | None = None
    display_name: str
    contact_phone: str | None = None
    must_change_password: bool = False
    status: str
    created_at: datetime
    updated_at: datetime
    roles: list[str] = []


class UserListOut(BaseModel):
    items: list[UserOut]
    total: int
    limit: int
    offset: int
