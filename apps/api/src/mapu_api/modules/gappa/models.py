from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from mapu_api.core.database import Base
from mapu_api.modules.organisation.models import utc_now


class AiMonthlyUsage(Base):
    """Atomic PostgreSQL monthly AI usage & budget ledger."""

    __tablename__ = "ai_monthly_usage"
    __table_args__ = (
        UniqueConstraint("month", "provider", "model", name="uq_ai_monthly_usage_key"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    month: Mapped[str] = mapped_column(String(7), index=True)  # YYYY-MM
    provider: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(120))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cached_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    translated_characters: Mapped[int] = mapped_column(Integer, default=0)
    audio_seconds: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost_inr: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("0.000000"))
    reserved_cost_inr: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("0.000000"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
