from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from mapu_api.core.database import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class ConstituencyGeospatialMetadata(Base):
    """Authoritative WGS84 (SRID 4326) boundary geometry and provenance for a constituency."""

    __tablename__ = "constituency_geospatial_metadata"
    __table_args__ = (
        CheckConstraint(
            "geometry_type IN ('Polygon', 'MultiPolygon')",
            name="ck_const_geo_geometry_type",
        ),
        CheckConstraint("srid = 4326", name="ck_const_geo_srid_4326"),
        CheckConstraint(
            "verification_status IN ('verified', 'provisional', 'unverified')",
            name="ck_const_geo_verification_status",
        ),
        CheckConstraint(
            "bbox_min_lon >= -180.0 AND bbox_max_lon <= 180.0 AND bbox_min_lon <= bbox_max_lon",
            name="ck_const_geo_bbox_lon",
        ),
        CheckConstraint(
            "bbox_min_lat >= -90.0 AND bbox_max_lat <= 90.0 AND bbox_min_lat <= bbox_max_lat",
            name="ck_const_geo_bbox_lat",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    constituency_id: Mapped[UUID] = mapped_column(
        ForeignKey("constituencies.id", ondelete="RESTRICT"),
        unique=True,
        index=True,
    )
    feature_id: Mapped[str] = mapped_column(String(80), index=True)
    geometry_type: Mapped[str] = mapped_column(String(24))
    srid: Mapped[int] = mapped_column(Integer, default=4326)
    geometry_json: Mapped[dict[str, Any]] = mapped_column(JSONB)
    bbox_min_lon: Mapped[float] = mapped_column(Float)
    bbox_min_lat: Mapped[float] = mapped_column(Float)
    bbox_max_lon: Mapped[float] = mapped_column(Float)
    bbox_max_lat: Mapped[float] = mapped_column(Float)
    verification_status: Mapped[str] = mapped_column(String(24), default="provisional")
    geometry_source: Mapped[str] = mapped_column(String(300))
    source_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_license: Mapped[str | None] = mapped_column(String(160), nullable=True)
    verified_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class BoothGeospatialMetadata(Base):
    """WGS84 (SRID 4326) point coordinates, candidate staging, and verification audit for a booth.

    Missing or unverified coordinates remain nullable in longitude/latitude/geometry_json.
    Candidate coordinates are staged separately until an authorised Admin verifies them.
    """

    __tablename__ = "booth_geospatial_metadata"
    __table_args__ = (
        CheckConstraint("geometry_type = 'Point'", name="ck_booth_geo_geometry_type"),
        CheckConstraint("srid = 4326", name="ck_booth_geo_srid_4326"),
        CheckConstraint(
            "verification_status IN ('unavailable', 'candidate', 'verified', 'rejected')",
            name="ck_booth_geo_verification_status",
        ),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)",
            name="ck_booth_geo_lon_range",
        ),
        CheckConstraint(
            "latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)",
            name="ck_booth_geo_lat_range",
        ),
        CheckConstraint(
            "(longitude IS NULL AND latitude IS NULL) OR (longitude IS NOT NULL AND latitude IS NOT NULL)",
            name="ck_booth_geo_lon_lat_pair",
        ),
        CheckConstraint(
            "candidate_longitude IS NULL OR (candidate_longitude >= -180.0 AND candidate_longitude <= 180.0)",
            name="ck_booth_geo_cand_lon_range",
        ),
        CheckConstraint(
            "candidate_latitude IS NULL OR (candidate_latitude >= -90.0 AND candidate_latitude <= 90.0)",
            name="ck_booth_geo_cand_lat_range",
        ),
        CheckConstraint(
            "(candidate_longitude IS NULL AND candidate_latitude IS NULL) OR (candidate_longitude IS NOT NULL AND candidate_latitude IS NOT NULL)",
            name="ck_booth_geo_cand_lon_lat_pair",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    booth_id: Mapped[UUID] = mapped_column(
        ForeignKey("booths.id", ondelete="RESTRICT"),
        unique=True,
        index=True,
    )
    geometry_type: Mapped[str] = mapped_column(String(16), default="Point")
    srid: Mapped[int] = mapped_column(Integer, default=4326)

    # Verified point coordinates (strictly NULL unless verification_status == 'verified')
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    geometry_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    coordinate_source: Mapped[str | None] = mapped_column(String(300), nullable=True)
    source_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Candidate coordinates awaiting Admin review
    candidate_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    candidate_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    candidate_source: Mapped[str | None] = mapped_column(String(300), nullable=True)
    candidate_source_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    candidate_submitted_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    candidate_submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    verification_status: Mapped[str] = mapped_column(String(24), default="unavailable", index=True)
    within_constituency_boundary: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


Index(
    "ix_booth_geo_lon_lat",
    BoothGeospatialMetadata.longitude,
    BoothGeospatialMetadata.latitude,
)
