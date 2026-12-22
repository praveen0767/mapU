from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class DatasetProvenance(BaseModel):
    model_config = ConfigDict(frozen=True)

    source_urls: list[str] = []
    source_sha256: list[str] = []
    authority: str | None = None
    revision: str | None = None


class DatasetStatus(BaseModel):
    dataset_id: str
    name: str
    geographic_level: str
    table: str
    record_count: int
    status: Literal["available", "partial", "unavailable", "no_records"]
    verification_status: Literal["verified", "source_referenced", "provisional", "not_applicable"]
    last_updated_at: datetime | None = None
    age_days: int | None = None
    provenance: DatasetProvenance = DatasetProvenance()
    warnings: list[str] = []


class DataSourceStatusResponse(BaseModel):
    generated_at: datetime
    datasets: list[DatasetStatus]
    warning_count: int
    import_pipeline: str = (
        "Controlled import batches are tracked in PostgreSQL (import_batches) with zero-PII "
        "validation, admin approval/commit, rollback support, and idempotent CLI synchronization."
    )
    freshness_policy: str = (
        "No approved freshness threshold exists; age in days is reported without a stale/fresh "
        "judgement."
    )


class AccessHealth(BaseModel):
    users_total: int
    users_active: int
    users_deactivated: int
    users_pending: int
    mfa_enabled_users: int
    active_sessions: int
    role_assignments: dict[str, int]
    users_without_active_role: int


class AuditHealth(BaseModel):
    events_total: int
    events_last_24h: int
    non_success_events_last_24h: int
    top_actions_last_7d: dict[str, int]
    audit_log_mutation_endpoints: Literal["none"] = "none"


class PolicyStatus(BaseModel):
    policy: str
    version: str
    value: str
    status: str
    approved: bool
    note: str


class GovernanceSummaryResponse(BaseModel):
    generated_at: datetime
    access: AccessHealth
    audit: AuditHealth
    policies: list[PolicyStatus]
    dataset_warning_count: int
    open_items: list[str]
