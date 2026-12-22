"""add constituency and booth geospatial metadata tables

Revision ID: c4d5e6f7a8b9
Revises: b3c4d5e6f7a8
Create Date: 2026-12-22 14:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "c4d5e6f7a8b9"
down_revision: str | Sequence[str] | None = "b3c4d5e6f7a8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "constituency_geospatial_metadata",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("constituency_id", sa.Uuid(), nullable=False),
        sa.Column("feature_id", sa.String(length=80), nullable=False),
        sa.Column("geometry_type", sa.String(length=24), nullable=False),
        sa.Column("srid", sa.Integer(), nullable=False),
        sa.Column("geometry_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("bbox_min_lon", sa.Float(), nullable=False),
        sa.Column("bbox_min_lat", sa.Float(), nullable=False),
        sa.Column("bbox_max_lon", sa.Float(), nullable=False),
        sa.Column("bbox_max_lat", sa.Float(), nullable=False),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("geometry_source", sa.String(length=300), nullable=False),
        sa.Column("source_reference", sa.String(length=500), nullable=True),
        sa.Column("source_license", sa.String(length=160), nullable=True),
        sa.Column("verified_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "geometry_type IN ('Polygon', 'MultiPolygon')",
            name="ck_const_geo_geometry_type",
        ),
        sa.CheckConstraint("srid = 4326", name="ck_const_geo_srid_4326"),
        sa.CheckConstraint(
            "verification_status IN ('verified', 'provisional', 'unverified')",
            name="ck_const_geo_verification_status",
        ),
        sa.CheckConstraint(
            "bbox_min_lon >= -180.0 AND bbox_max_lon <= 180.0 AND bbox_min_lon <= bbox_max_lon",
            name="ck_const_geo_bbox_lon",
        ),
        sa.CheckConstraint(
            "bbox_min_lat >= -90.0 AND bbox_max_lat <= 90.0 AND bbox_min_lat <= bbox_max_lat",
            name="ck_const_geo_bbox_lat",
        ),
        sa.ForeignKeyConstraint(["constituency_id"], ["constituencies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["verified_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_constituency_geospatial_metadata_constituency_id",
        "constituency_geospatial_metadata",
        ["constituency_id"],
        unique=True,
    )
    op.create_index(
        "ix_constituency_geospatial_metadata_feature_id",
        "constituency_geospatial_metadata",
        ["feature_id"],
        unique=False,
    )

    op.create_table(
        "booth_geospatial_metadata",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("booth_id", sa.Uuid(), nullable=False),
        sa.Column("geometry_type", sa.String(length=16), nullable=False),
        sa.Column("srid", sa.Integer(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("geometry_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("coordinate_source", sa.String(length=300), nullable=True),
        sa.Column("source_reference", sa.String(length=500), nullable=True),
        sa.Column("candidate_longitude", sa.Float(), nullable=True),
        sa.Column("candidate_latitude", sa.Float(), nullable=True),
        sa.Column("candidate_source", sa.String(length=300), nullable=True),
        sa.Column("candidate_source_reference", sa.String(length=500), nullable=True),
        sa.Column("candidate_submitted_by", sa.Uuid(), nullable=True),
        sa.Column("candidate_submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("within_constituency_boundary", sa.Boolean(), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("verified_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("geometry_type = 'Point'", name="ck_booth_geo_geometry_type"),
        sa.CheckConstraint("srid = 4326", name="ck_booth_geo_srid_4326"),
        sa.CheckConstraint(
            "verification_status IN ('unavailable', 'candidate', 'verified', 'rejected')",
            name="ck_booth_geo_verification_status",
        ),
        sa.CheckConstraint(
            "longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)",
            name="ck_booth_geo_lon_range",
        ),
        sa.CheckConstraint(
            "latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)",
            name="ck_booth_geo_lat_range",
        ),
        sa.CheckConstraint(
            "(longitude IS NULL AND latitude IS NULL) OR (longitude IS NOT NULL AND latitude IS NOT NULL)",
            name="ck_booth_geo_lon_lat_pair",
        ),
        sa.CheckConstraint(
            "candidate_longitude IS NULL OR (candidate_longitude >= -180.0 AND candidate_longitude <= 180.0)",
            name="ck_booth_geo_cand_lon_range",
        ),
        sa.CheckConstraint(
            "candidate_latitude IS NULL OR (candidate_latitude >= -90.0 AND candidate_latitude <= 90.0)",
            name="ck_booth_geo_cand_lat_range",
        ),
        sa.CheckConstraint(
            "(candidate_longitude IS NULL AND candidate_latitude IS NULL) OR (candidate_longitude IS NOT NULL AND candidate_latitude IS NOT NULL)",
            name="ck_booth_geo_cand_lon_lat_pair",
        ),
        sa.ForeignKeyConstraint(["booth_id"], ["booths.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["candidate_submitted_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["verified_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_booth_geospatial_metadata_booth_id",
        "booth_geospatial_metadata",
        ["booth_id"],
        unique=True,
    )
    op.create_index(
        "ix_booth_geospatial_metadata_verification_status",
        "booth_geospatial_metadata",
        ["verification_status"],
        unique=False,
    )
    op.create_index(
        "ix_booth_geo_lon_lat",
        "booth_geospatial_metadata",
        ["longitude", "latitude"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_booth_geo_lon_lat", table_name="booth_geospatial_metadata")
    op.drop_index(
        "ix_booth_geospatial_metadata_verification_status",
        table_name="booth_geospatial_metadata",
    )
    op.drop_index("ix_booth_geospatial_metadata_booth_id", table_name="booth_geospatial_metadata")
    op.drop_table("booth_geospatial_metadata")
    op.drop_index(
        "ix_constituency_geospatial_metadata_feature_id",
        table_name="constituency_geospatial_metadata",
    )
    op.drop_index(
        "ix_constituency_geospatial_metadata_constituency_id",
        table_name="constituency_geospatial_metadata",
    )
    op.drop_table("constituency_geospatial_metadata")
