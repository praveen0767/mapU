from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from mapu_api.core.database import Base
from mapu_api.modules.organisation.models import utc_now


class HouseholdReference(Base):
    __tablename__ = "household_references"
    __table_args__ = (
        CheckConstraint(
            "status IN ('available', 'assigned', 'in_progress', 'completed', 'declined', 'inactive')",
            name="ck_household_references_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    booth_id: Mapped[UUID] = mapped_column(ForeignKey("booths.id", ondelete="RESTRICT"), index=True)
    reference_code: Mapped[str] = mapped_column(String(32), unique=True)
    status: Mapped[str] = mapped_column(String(24), default="available")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


Index(
    "ix_household_references_booth_status",
    HouseholdReference.booth_id,
    HouseholdReference.status,
)


class BoothElector(Base):
    """Booth-scoped elector roster for person-by-person check-in workflow."""

    __tablename__ = "booth_electors"
    __table_args__ = (
        UniqueConstraint("booth_id", "serial_number", name="uq_booth_electors_booth_serial"),
        CheckConstraint(
            "availability_status IN ('available', 'not_available')",
            name="ck_booth_electors_availability",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    booth_id: Mapped[UUID] = mapped_column(ForeignKey("booths.id", ondelete="RESTRICT"), index=True)
    part_number: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    serial_number: Mapped[int] = mapped_column(Integer)
    full_name: Mapped[str] = mapped_column(String(200))
    relative_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    relative_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    house_no: Mapped[str | None] = mapped_column(String(120), nullable=True)
    section_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    address: Mapped[str] = mapped_column(String(400))
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(32), nullable=True)
    epic_no: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    availability_status: Mapped[str] = mapped_column(String(32), default="available")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    source_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


Index("ix_booth_electors_booth_name", BoothElector.booth_id, BoothElector.full_name)
Index(
    "ix_booth_electors_full_name_lower",
    BoothElector.booth_id,
    func.lower(BoothElector.full_name),
)


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('assigned', 'pending', 'in_progress', 'completed', 'declined', 'reassigned', 'cancelled')",
            name="ck_assignments_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    household_reference_id: Mapped[UUID] = mapped_column(
        ForeignKey("household_references.id", ondelete="RESTRICT"), index=True
    )
    booth_id: Mapped[UUID] = mapped_column(ForeignKey("booths.id", ondelete="RESTRICT"), index=True)
    elector_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("booth_electors.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    field_worker_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    assigned_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(24), default="assigned")
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


Index(
    "uq_assignments_active_ref",
    Assignment.household_reference_id,
    unique=True,
    postgresql_where=text("valid_to IS NULL AND status IN ('assigned', 'pending', 'in_progress')"),
)
Index(
    "ix_assignments_worker_window",
    Assignment.field_worker_id,
    Assignment.valid_to,
    Assignment.valid_from,
)


class BoothDailyAssignment(Base):
    """Next-day / date-scoped booth-to-surveyor operational assignment plan."""

    __tablename__ = "booth_daily_assignments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('assigned', 'accepted', 'in_progress', 'completed', 'cancelled')",
            name="ck_booth_daily_assignments_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    assignment_date: Mapped[date] = mapped_column(Date, index=True)
    booth_id: Mapped[UUID] = mapped_column(ForeignKey("booths.id", ondelete="RESTRICT"), index=True)
    field_worker_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    assigned_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    updated_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    cancelled_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(24), default="assigned")
    instruction: Mapped[str | None] = mapped_column(String(500), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


Index(
    "uq_booth_daily_assignments_active",
    BoothDailyAssignment.assignment_date,
    BoothDailyAssignment.booth_id,
    BoothDailyAssignment.field_worker_id,
    unique=True,
    postgresql_where=text("status != 'cancelled'"),
)
Index(
    "uq_booth_daily_assignments_idempotency",
    BoothDailyAssignment.assigned_by,
    BoothDailyAssignment.idempotency_key,
    unique=True,
    postgresql_where=text("idempotency_key IS NOT NULL"),
)


class SurveyPhase(Base):
    """Multi-booth, multi-day fieldwork phase grouping booths and assigned surveyors."""

    __tablename__ = "survey_phases"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'active', 'paused', 'completed', 'cancelled')",
            name="ck_survey_phases_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    constituency_id: Mapped[UUID] = mapped_column(
        ForeignKey("constituencies.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = mapped_column(String(24), default="draft", index=True)
    planned_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    target_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completion_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    updated_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class SurveyPhaseBooth(Base):
    """Many-to-many link assigning booths to a SurveyPhase with independent completion."""

    __tablename__ = "survey_phase_booths"
    __table_args__ = (
        UniqueConstraint("phase_id", "booth_id", name="uq_survey_phase_booths_phase_booth"),
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed')",
            name="ck_survey_phase_booths_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    phase_id: Mapped[UUID] = mapped_column(
        ForeignKey("survey_phases.id", ondelete="CASCADE"), index=True
    )
    booth_id: Mapped[UUID] = mapped_column(ForeignKey("booths.id", ondelete="RESTRICT"), index=True)
    status: Mapped[str] = mapped_column(String(24), default="pending")
    added_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    completion_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)


class SurveyPhaseSurveyor(Base):
    """Many-to-many membership granting a FIELD_WORKER access to all booths in an active phase."""

    __tablename__ = "survey_phase_surveyors"
    __table_args__ = (
        UniqueConstraint(
            "phase_id", "field_worker_id", name="uq_survey_phase_surveyors_phase_worker"
        ),
        CheckConstraint(
            "status IN ('active', 'removed')",
            name="ck_survey_phase_surveyors_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    phase_id: Mapped[UUID] = mapped_column(
        ForeignKey("survey_phases.id", ondelete="CASCADE"), index=True
    )
    field_worker_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = mapped_column(String(24), default="active")
    assigned_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    removed_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
