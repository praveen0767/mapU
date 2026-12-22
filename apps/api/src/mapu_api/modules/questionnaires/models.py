from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mapu_api.core.database import Base
from mapu_api.modules.organisation.models import utc_now


class SurveyVersion(Base):
    __tablename__ = "survey_versions"
    __table_args__ = (
        UniqueConstraint("code", "version_number", name="uq_survey_versions_code_ver"),
        CheckConstraint(
            "status IN ('draft', 'in_review', 'published', 'retired')",
            name="ck_survey_versions_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64))
    version_number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="draft")
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    submitted_for_review_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    published_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    questions: Mapped[list["Question"]] = relationship(
        back_populates="survey_version",
        cascade="all, delete-orphan",
        order_by="Question.display_order",
        lazy="raise",
    )


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (
        UniqueConstraint("survey_version_id", "question_key", name="uq_questions_version_key"),
        UniqueConstraint("survey_version_id", "display_order", name="uq_questions_version_order"),
        CheckConstraint(
            "question_type IN ('single_choice', 'multiple_choice', 'yes_no', 'numeric', 'short_structured')",
            name="ck_questions_type",
        ),
        CheckConstraint(
            "visit_stage IN ('visit_1', 'visit_2', 'both')",
            name="ck_questions_visit_stage",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    survey_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("survey_versions.id", ondelete="CASCADE"), index=True
    )
    question_key: Mapped[str] = mapped_column(String(64))
    prompt_text: Mapped[str] = mapped_column(String(500))
    question_type: Mapped[str] = mapped_column(String(32))
    visit_stage: Mapped[str] = mapped_column(String(16), default="visit_1")
    display_order: Mapped[int] = mapped_column(Integer)
    is_required: Mapped[bool] = mapped_column(Boolean, default=True)
    validation_rules: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    survey_version: Mapped[SurveyVersion] = relationship(back_populates="questions", lazy="raise")
    options: Mapped[list["QuestionOption"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="QuestionOption.display_order",
        lazy="raise",
    )


class QuestionOption(Base):
    __tablename__ = "question_options"
    __table_args__ = (
        UniqueConstraint("question_id", "option_code", name="uq_options_question_code"),
        UniqueConstraint("question_id", "display_order", name="uq_options_question_order"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    question_id: Mapped[UUID] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )
    option_code: Mapped[str] = mapped_column(String(64))
    option_label: Mapped[str] = mapped_column(String(240))
    display_order: Mapped[int] = mapped_column(Integer)

    question: Mapped[Question] = relationship(back_populates="options", lazy="raise")
