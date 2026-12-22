from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from mapu_api.core.database import Base
from mapu_api.modules.organisation.models import utc_now


class ResearchSummary(Base):
    """Evidence-backed research summary authored by Researchers, approved by Company Admin, read by Candidate."""

    __tablename__ = "research_summaries"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'in_review', 'published', 'archived')",
            name="ck_research_summaries_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(240))
    constituency_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("constituencies.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    geographic_scope: Mapped[str] = mapped_column(String(200))
    reporting_period: Mapped[str] = mapped_column(String(120))
    findings: Mapped[str] = mapped_column(Text)
    methodology: Mapped[str] = mapped_column(Text)
    source_references: Mapped[str] = mapped_column(Text)
    preparation_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[str] = mapped_column(String(24), default="draft", index=True)
    author_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    reviewer_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_for_review_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


Index(
    "ix_research_summaries_status_date",
    ResearchSummary.status,
    ResearchSummary.preparation_date.desc(),
)
