from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

CoordinateStatus = Literal["unavailable", "candidate", "verified", "rejected"]
BoundaryVerificationStatus = Literal["verified", "provisional", "unverified", "unavailable"]
BoothOperationalState = Literal[
    "no_operational_data",
    "unassigned",
    "assigned",
    "in_progress",
    "completed",
]


class ConstituencyGeometryOut(BaseModel):
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    feature_id: str | None
    geometry_type: str | None
    srid: int = 4326
    geometry: dict[str, Any] | None
    bbox: list[float] | None  # [minLon, minLat, maxLon, maxLat]
    center: list[float] | None  # [lon, lat]
    verification_status: BoundaryVerificationStatus
    source: str | None
    source_reference: str | None
    source_license: str | None
    geometry_valid: bool
    validation_issues: list[str]
    verified_at: datetime | None
    updated_at: datetime | None


class BoothCandidateCoordinateOut(BaseModel):
    longitude: float
    latitude: float
    source: str | None
    source_reference: str | None
    submitted_by_name: str | None
    submitted_at: datetime | None
    within_constituency_boundary: bool | None


class BoothVoterSummaryOut(BaseModel):
    total_voters: int = 0
    male_count: int = 0
    female_count: int = 0
    other_count: int = 0
    male_voter_names: list[str] = Field(default_factory=list)
    female_voter_names: list[str] = Field(default_factory=list)


class BoothVoterListItemOut(BaseModel):
    id: UUID
    serial_number: int
    full_name: str
    gender: str | None
    age: int | None
    relative_name: str | None
    house_no: str | None


class BoothVoterListOut(BaseModel):
    booth_id: UUID
    booth_code: str
    polling_station_name: str
    total: int
    male_count: int
    female_count: int
    limit: int
    offset: int
    items: list[BoothVoterListItemOut]


class BoothGeospatialOut(BaseModel):
    booth_id: UUID
    constituency_id: UUID
    constituency_code: str
    booth_code: str
    polling_station_name: str
    booth_short: str
    status: str
    geometry_type: str = "Point"
    srid: int = 4326
    geometry: dict[str, Any] | None  # Populated ONLY when coordinate_status == 'verified'
    longitude: float | None
    latitude: float | None
    coordinate_status: CoordinateStatus
    coordinate_source: str | None
    source_reference: str | None
    booth_source_reference: str | None
    within_constituency_boundary: bool | None
    candidate: BoothCandidateCoordinateOut | None
    voter_summary: BoothVoterSummaryOut = Field(default_factory=BoothVoterSummaryOut)
    review_notes: str | None
    verified_by_name: str | None
    verified_at: datetime | None
    updated_at: datetime | None


class ConstituencyBoothsGeospatialOut(BaseModel):
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    total_booths: int
    verified_count: int
    candidate_count: int
    unavailable_count: int
    rejected_count: int
    booths: list[BoothGeospatialOut]


class BoothOperationalMapItemOut(BaseModel):
    booth_id: UUID
    booth_code: str
    polling_station_name: str
    booth_short: str
    operational_state: BoothOperationalState
    total_references: int
    unassigned_references: int
    assigned_references: int
    pending_assignments: int
    declined_assignments: int
    draft_visits: int
    submitted_v1: int
    eligible_v2: int
    submitted_v2: int
    visit_1_pct: float | None
    visit_2_pct: float | None
    overall_completion_pct: float | None
    data_availability: Literal["available", "no_records"]
    last_activity_at: datetime | None


class ConstituencyElectorAggregateOut(BaseModel):
    available: bool
    geographic_level: Literal["constituency"] = "constituency"
    roll_year: int | None = None
    roll_type: str | None = None
    publication_date: str | None = None
    total_electors: int | None = None
    male_electors: int | None = None
    female_electors: int | None = None
    third_gender_electors: int | None = None
    publisher: str | None = None
    source_url: str | None = None
    verification_status: str | None = None
    note: str


class ConstituencyOperationalMapOut(BaseModel):
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    generated_at: datetime
    period_start: str | None
    period_end: str | None
    total_booths: int
    assigned_booths: int
    unassigned_booths: int
    booths_in_progress: int
    completed_booths: int
    no_data_booths: int
    total_references: int
    assigned_references: int
    pending_assignments: int
    declined_assignments: int
    draft_visits: int
    submitted_v1: int
    eligible_v2: int
    submitted_v2: int
    visit_1_completion_pct: float | None
    visit_2_completion_pct: float | None
    overall_completion_pct: float | None
    elector_summary: ConstituencyElectorAggregateOut
    booths: list[BoothOperationalMapItemOut]


class DuplicateCoordinateGroupOut(BaseModel):
    longitude: float
    latitude: float
    booth_codes: list[str]


class GeographicQualityOut(BaseModel):
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    generated_at: datetime
    postgis_available: bool
    storage_mode: str
    boundary_verification_status: BoundaryVerificationStatus
    boundary_source: str | None
    boundary_valid: bool
    boundary_issues: list[str]
    total_booths: int
    verified_coordinates: int
    candidate_coordinates: int
    unavailable_coordinates: int
    rejected_coordinates: int
    coordinate_completeness_pct: float | None
    duplicate_coordinate_groups: list[DuplicateCoordinateGroupOut]
    outside_boundary_booths: list[str]
    missing_source_metadata_booths: list[str]
    missing_location_booth_codes: list[str]
    source_freshness_at: datetime | None
    limitations: list[str]


class MapLayerLegendItemOut(BaseModel):
    label: str
    color: str
    shape: Literal["polygon", "circle", "ring", "dashed"] = "circle"


class MapLayerConfigOut(BaseModel):
    layer_id: str
    code: str
    title: str
    description: str
    geographic_level: Literal["constituency", "booth"]
    default_visible: bool
    available: bool
    feature_count: int
    attributes: list[str]
    unavailable_reason: str | None = None
    legend: list[MapLayerLegendItemOut]


class ConstituencyLayersOut(BaseModel):
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    generated_at: datetime
    layers: list[MapLayerConfigOut]


class CadreGeospatialMemberOut(BaseModel):
    id: UUID
    serial_number: int
    full_name: str
    village: str
    phone_number: str
    source_reference: str | None
    updated_at: datetime


class BoothCadreGeospatialOut(BaseModel):
    booth_id: UUID
    booth_code: str
    booth_number: int
    polling_station_name: str
    booth_short: str
    longitude: float | None
    latitude: float | None
    coordinate_status: CoordinateStatus
    within_constituency_boundary: bool | None
    cadre_count: int
    villages: list[str]
    cadres: list[CadreGeospatialMemberOut]


class ConstituencyCadreGeospatialOut(BaseModel):
    constituency_id: UUID
    constituency_code: str
    constituency_name: str
    generated_at: datetime
    total_cadres: int
    booths_with_cadres: int
    mapped_booths: int
    unmapped_booths: int
    villages: list[str]
    booths: list[BoothCadreGeospatialOut]


class BoothCandidateCoordinateIn(BaseModel):
    longitude: float = Field(..., ge=-180.0, le=180.0)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    coordinate_source: str = Field(..., min_length=3, max_length=300)
    source_reference: str = Field(..., min_length=3, max_length=500)
    review_notes: str | None = Field(default=None, max_length=1000)


class BoothVerifyCoordinateIn(BaseModel):
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    coordinate_source: str | None = Field(default=None, min_length=3, max_length=300)
    source_reference: str | None = Field(default=None, min_length=3, max_length=500)
    review_notes: str | None = Field(default=None, max_length=1000)


class BoothRejectCoordinateIn(BaseModel):
    review_notes: str = Field(..., min_length=3, max_length=1000)
    reset_to_unavailable: bool = Field(default=False)
