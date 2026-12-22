from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mapu_api.core.database import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'active', 'deactivated')", name="ck_users_status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    email: Mapped[str | None] = mapped_column(String(320), unique=True, nullable=True)
    username: Mapped[str | None] = mapped_column(String(160), nullable=True)
    display_name: Mapped[str] = mapped_column(String(160))
    contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    role_assignments: Mapped[list["UserRole"]] = relationship(
        back_populates="user", foreign_keys="UserRole.user_id", lazy="raise"
    )
    geographic_scopes: Mapped[list["UserGeographicScope"]] = relationship(
        back_populates="user", foreign_keys="UserGeographicScope.user_id", lazy="raise"
    )


Index(
    "uq_users_username_lower",
    func.lower(User.username),
    unique=True,
    postgresql_where=User.username.is_not(None),
)


class Role(Base):
    __tablename__ = "roles"
    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    description: Mapped[str] = mapped_column(String(240))


class Permission(Base):
    __tablename__ = "permissions"
    code: Mapped[str] = mapped_column(String(80), primary_key=True)
    description: Mapped[str] = mapped_column(String(240))


class RolePermission(Base):
    __tablename__ = "role_permissions"
    role_code: Mapped[str] = mapped_column(
        ForeignKey("roles.code", ondelete="RESTRICT"), primary_key=True
    )
    permission_code: Mapped[str] = mapped_column(
        ForeignKey("permissions.code", ondelete="RESTRICT"), primary_key=True
    )
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class UserRole(Base):
    __tablename__ = "user_roles"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    role_code: Mapped[str] = mapped_column(
        ForeignKey("roles.code", ondelete="RESTRICT"), index=True
    )
    assigned_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    user: Mapped[User] = relationship(
        foreign_keys=[user_id], back_populates="role_assignments", lazy="raise"
    )


Index(
    "uq_user_roles_active",
    UserRole.user_id,
    UserRole.role_code,
    unique=True,
    postgresql_where=UserRole.revoked_at.is_(None),
)


class Constituency(Base):
    __tablename__ = "constituencies"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'inactive')", name="ck_constituencies_status"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20))
    source_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    booths: Mapped[list["Booth"]] = relationship(back_populates="constituency", lazy="raise")


class Booth(Base):
    __tablename__ = "booths"
    __table_args__ = (
        UniqueConstraint("constituency_id", "code", name="uq_booths_constituency_code"),
        UniqueConstraint("id", "constituency_id", name="uq_booths_id_constituency"),
        CheckConstraint("status IN ('active', 'inactive')", name="ck_booths_status"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    constituency_id: Mapped[UUID] = mapped_column(
        ForeignKey("constituencies.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(64))
    display_name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20))
    source_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    constituency: Mapped[Constituency] = relationship(back_populates="booths", lazy="raise")


class UserGeographicScope(Base):
    __tablename__ = "user_geographic_scopes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["booth_id", "constituency_id"],
            ["booths.id", "booths.constituency_id"],
            ondelete="RESTRICT",
            name="fk_scope_booth_constituency",
        ),
        CheckConstraint(
            "booth_id IS NULL OR constituency_id IS NOT NULL", name="ck_scope_has_constituency"
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    constituency_id: Mapped[UUID] = mapped_column(
        ForeignKey("constituencies.id", ondelete="RESTRICT"), index=True
    )
    booth_id: Mapped[UUID | None] = mapped_column(nullable=True)
    granted_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    user: Mapped[User] = relationship(
        foreign_keys=[user_id], back_populates="geographic_scopes", lazy="raise"
    )


Index(
    "uq_scope_constituency",
    UserGeographicScope.user_id,
    UserGeographicScope.constituency_id,
    unique=True,
    postgresql_where=text("booth_id IS NULL"),
)
Index(
    "uq_scope_booth",
    UserGeographicScope.user_id,
    UserGeographicScope.booth_id,
    unique=True,
    postgresql_where=text("booth_id IS NOT NULL"),
)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    actor_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(100))
    target_type: Mapped[str] = mapped_column(String(80))
    target_id: Mapped[UUID | None] = mapped_column(nullable=True)
    outcome: Mapped[str] = mapped_column(String(32))
    request_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


Index("ix_audit_events_time_actor", AuditEvent.occurred_at, AuditEvent.actor_user_id)


class ElectionEvent(Base):
    __tablename__ = "election_events"
    __table_args__ = (
        UniqueConstraint(
            "constituency_id",
            "election_year",
            "election_type",
            name="uq_election_events_const_year_type",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    constituency_id: Mapped[UUID] = mapped_column(
        ForeignKey("constituencies.id", ondelete="RESTRICT"), index=True
    )
    election_year: Mapped[int] = mapped_column(Integer)
    election_type: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(240))
    source_reference: Mapped[str] = mapped_column(String(500))
    source_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    total_electors: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_votes_polled: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class BoothElectionResult(Base):
    __tablename__ = "booth_election_results"
    __table_args__ = (
        UniqueConstraint(
            "election_event_id",
            "booth_id",
            "candidate_label",
            name="uq_booth_election_results_event_booth_cand",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    election_event_id: Mapped[UUID] = mapped_column(
        ForeignKey("election_events.id", ondelete="RESTRICT"), index=True
    )
    booth_id: Mapped[UUID] = mapped_column(ForeignKey("booths.id", ondelete="RESTRICT"), index=True)
    candidate_label: Mapped[str] = mapped_column(String(200))
    party_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    valid_votes: Mapped[int] = mapped_column(Integer)
    nota_votes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rejected_votes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_reference: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ConstituencyElectorSummary(Base):
    """Non-personal aggregate elector summary by constituency, roll year, and roll type."""

    __tablename__ = "constituency_elector_summaries"
    __table_args__ = (
        UniqueConstraint(
            "constituency_id",
            "roll_year",
            "roll_type",
            "source_sha256",
            name="uq_elector_summary_const_year_type_sha",
        ),
        CheckConstraint("roll_type IN ('draft', 'final')", name="ck_elector_summary_roll_type"),
        CheckConstraint(
            "verification_status IN ('verified', 'provisional', 'unverified')",
            name="ck_elector_summary_verification_status",
        ),
        CheckConstraint(
            "total_electors = male_electors + female_electors + third_gender_electors",
            name="ck_elector_summary_arithmetic",
        ),
        CheckConstraint(
            "total_electors >= 0 AND male_electors >= 0 AND female_electors >= 0 AND third_gender_electors >= 0",
            name="ck_elector_summary_non_negative",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    constituency_id: Mapped[UUID] = mapped_column(
        ForeignKey("constituencies.id", ondelete="RESTRICT"), index=True
    )
    roll_year: Mapped[int] = mapped_column(Integer)
    roll_type: Mapped[str] = mapped_column(String(16))
    publication_date: Mapped[str | None] = mapped_column(String(64), nullable=True)
    total_electors: Mapped[int] = mapped_column(Integer)
    male_electors: Mapped[int] = mapped_column(Integer)
    female_electors: Mapped[int] = mapped_column(Integer)
    third_gender_electors: Mapped[int] = mapped_column(Integer)
    publisher: Mapped[str] = mapped_column(String(200))
    source_url: Mapped[str] = mapped_column(String(500))
    source_sha256: Mapped[str] = mapped_column(String(64))
    retrieval_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    verification_status: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class CadreMember(Base):
    """Party cadre directory linked to constituency and booth (Admin & Researcher only)."""

    __tablename__ = "cadre_members"
    __table_args__ = (
        UniqueConstraint(
            "booth_id",
            "full_name",
            "phone_number",
            name="uq_cadre_members_booth_name_phone",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    constituency_id: Mapped[UUID] = mapped_column(
        ForeignKey("constituencies.id", ondelete="RESTRICT"), index=True
    )
    booth_id: Mapped[UUID] = mapped_column(ForeignKey("booths.id", ondelete="RESTRICT"), index=True)
    booth_number: Mapped[int] = mapped_column(Integer)
    serial_number: Mapped[int] = mapped_column(Integer)
    full_name: Mapped[str] = mapped_column(String(200))
    village: Mapped[str] = mapped_column(String(160), index=True)
    phone_number: Mapped[str] = mapped_column(String(32))
    source_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
