from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mapu_api.core.database import Base
from mapu_api.modules.organisation.models import utc_now


class Visit(Base):
    __tablename__ = "visits"
    __table_args__ = (
        UniqueConstraint("household_reference_id", "visit_number", name="uq_visits_ref_number"),
        CheckConstraint("visit_number IN (1, 2)", name="ck_visits_number"),
        CheckConstraint("status IN ('draft', 'submitted')", name="ck_visits_status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    household_reference_id: Mapped[UUID] = mapped_column(
        ForeignKey("household_references.id", ondelete="RESTRICT"), index=True
    )
    assignment_id: Mapped[UUID] = mapped_column(
        ForeignKey("assignments.id", ondelete="RESTRICT"), index=True
    )
    field_worker_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    survey_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("survey_versions.id", ondelete="RESTRICT")
    )
    consent_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("consent_versions.id", ondelete="RESTRICT")
    )
    visit_number: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(24), default="draft")
    version_lock: Mapped[int] = mapped_column(Integer, default=1)
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    respondent_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    respondent_name_consent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_family_survey: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    shared_booth_issues_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    family_feedback_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    responses: Mapped[list["Response"]] = relationship(
        back_populates="visit", cascade="all, delete-orphan", lazy="raise"
    )
    family_members: Mapped[list["VisitElector"]] = relationship(
        back_populates="visit", cascade="all, delete-orphan", lazy="raise"
    )


Index(
    "uq_visits_idempotency",
    Visit.field_worker_id,
    Visit.idempotency_key,
    unique=True,
    postgresql_where=text("idempotency_key IS NOT NULL"),
)
Index("ix_visits_worker_submitted", Visit.field_worker_id, Visit.submitted_at)


class Response(Base):
    __tablename__ = "responses"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    visit_id: Mapped[UUID] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), index=True)
    question_id: Mapped[UUID] = mapped_column(ForeignKey("questions.id", ondelete="RESTRICT"))
    elector_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("booth_electors.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    yes_no_value: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    numeric_value: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    text_value: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    visit: Mapped[Visit] = relationship(back_populates="responses", lazy="raise")
    selected_options: Mapped[list["ResponseSelectedOption"]] = relationship(
        back_populates="response", cascade="all, delete-orphan", lazy="raise"
    )


Index(
    "uq_responses_visit_question_household",
    Response.visit_id,
    Response.question_id,
    unique=True,
    postgresql_where=text("elector_id IS NULL"),
)
Index(
    "uq_responses_visit_question_elector",
    Response.visit_id,
    Response.question_id,
    Response.elector_id,
    unique=True,
    postgresql_where=text("elector_id IS NOT NULL"),
)


class ResponseSelectedOption(Base):
    __tablename__ = "response_selected_options"

    response_id: Mapped[UUID] = mapped_column(
        ForeignKey("responses.id", ondelete="CASCADE"), primary_key=True
    )
    option_id: Mapped[UUID] = mapped_column(
        ForeignKey("question_options.id", ondelete="RESTRICT"), primary_key=True
    )

    response: Mapped[Response] = relationship(back_populates="selected_options", lazy="raise")


class VisitEvidencePhoto(Base):
    """Optional non-personal issue photo evidence attached to a field visit."""

    __tablename__ = "visit_evidence_photos"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    visit_id: Mapped[UUID] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), index=True)
    uploaded_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    purpose_acknowledged: Mapped[bool] = mapped_column(Boolean, default=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_filename: Mapped[str] = mapped_column(String(128), unique=True)
    mime_type: Mapped[str] = mapped_column(String(64))
    file_size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    exif_stripped: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class VisitElector(Base):
    """Elector-level family member record linked to a single family survey visit."""

    __tablename__ = "visit_electors"
    __table_args__ = (
        UniqueConstraint("visit_id", "elector_id", name="uq_visit_electors_visit_elector"),
        CheckConstraint(
            "colour_grade IN ('green', 'yellow', 'red', 'not_recorded')",
            name="ck_visit_electors_colour_grade",
        ),
        CheckConstraint(
            "NOT consent_granted OR consented_at IS NOT NULL",
            name="ck_visit_electors_consent_ts",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    visit_id: Mapped[UUID] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), index=True)
    elector_id: Mapped[UUID] = mapped_column(
        ForeignKey("booth_electors.id", ondelete="RESTRICT"), index=True
    )
    is_primary: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    consent_granted: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    consented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    family_connection: Mapped[str | None] = mapped_column(String(64), nullable=True)
    colour_grade: Mapped[str] = mapped_column(
        String(24), default="not_recorded", server_default=text("'not_recorded'"), nullable=False
    )
    personal_issue: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    personal_issue_category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    follow_up_priority: Mapped[str | None] = mapped_column(String(24), nullable=True)
    remarks: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    response_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    visit: Mapped[Visit] = relationship(back_populates="family_members", lazy="raise")


class ElectorRelationshipVerification(Base):
    """Explicit surveyor-verified relationship link between two electoral-roll records.

    Suggestions displayed in the UI NEVER create rows here automatically.
    Confirming a relationship here NEVER implies consent to be surveyed.
    """

    __tablename__ = "elector_relationship_verifications"
    __table_args__ = (
        UniqueConstraint(
            "person_a_elector_id",
            "person_b_elector_id",
            name="uq_rel_verif_pair",
        ),
        CheckConstraint(
            "person_a_elector_id <> person_b_elector_id",
            name="ck_rel_verif_not_self",
        ),
        CheckConstraint(
            "verification_status IN ('confirmed', 'corrected', 'dismissed', 'revoked')",
            name="ck_rel_verif_status",
        ),
        CheckConstraint(
            "confirmed_relationship IS NULL OR confirmed_relationship IN ("
            "'father', 'mother', 'husband', 'wife', 'son', 'daughter', "
            "'brother', 'sister', 'other_relative', 'unrelated_household_member', 'not_sure'"
            ")",
            name="ck_rel_verif_confirmed_type",
        ),
        CheckConstraint(
            "evidence_category IN ("
            "'STRONG_SOURCE_MATCH', 'SUPPORTED_HOUSEHOLD_MATCH', "
            "'POSSIBLE_MATCH', 'UNVERIFIED_HOUSEHOLD_MEMBER'"
            ")",
            name="ck_rel_verif_evidence_category",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    person_a_elector_id: Mapped[UUID] = mapped_column(
        ForeignKey("booth_electors.id", ondelete="RESTRICT"), index=True
    )
    person_b_elector_id: Mapped[UUID] = mapped_column(
        ForeignKey("booth_electors.id", ondelete="RESTRICT"), index=True
    )
    proposed_relationship: Mapped[str] = mapped_column(String(40))
    confirmed_relationship: Mapped[str | None] = mapped_column(String(40), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(24), index=True)
    evidence_category: Mapped[str] = mapped_column(String(40))
    evidence_source: Mapped[str] = mapped_column(String(120))
    verification_method: Mapped[str] = mapped_column(
        String(40), default="surveyor_manual", server_default=text("'surveyor_manual'")
    )
    verified_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    audit_notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
