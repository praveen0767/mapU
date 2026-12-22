"""Atomic PostgreSQL monthly budget ledger for GAPPA external AI spend."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.gappa.config import GappaSettings, gappa_settings
from mapu_api.modules.gappa.models import AiMonthlyUsage
from mapu_api.modules.gappa.schemas import GappaBudgetSummaryOut

# Sarvam Token Factory published rates (INR per 1M tokens, pre-tax)
GLM_INPUT_RATE = Decimal("13.50")
GLM_CACHED_RATE = Decimal("2.50")
GLM_OUTPUT_RATE = Decimal("45.00")

# Sarvam Translate formal pricing (INR per 1,000 billable characters, pre-tax)
TRANSLATE_RATE_PER_1K = Decimal("2.00")
# Sarvam EmbeddingGemma 2 published pricing (INR per 1M input tokens, pre-tax)
EMBEDDING_INPUT_RATE = Decimal("2.00")
MILLION = Decimal(1000000)
THOUSAND = Decimal(1000)


def current_month_key() -> str:
    return datetime.now(UTC).strftime("%Y-%m")


def glm_cost_inr(input_tokens: int, cached_tokens: int, output_tokens: int) -> Decimal:
    """Compute exact pre-tax INR cost for GLM 5.3 Flash token counts."""
    valid_cached = min(max(0, cached_tokens), max(0, input_tokens))
    uncached = max(0, input_tokens - valid_cached)
    out = max(0, output_tokens)
    cost = (
        Decimal(uncached) * GLM_INPUT_RATE
        + Decimal(valid_cached) * GLM_CACHED_RATE
        + Decimal(out) * GLM_OUTPUT_RATE
    ) / MILLION
    return cost.quantize(Decimal("0.000001"))


def translate_cost_inr(characters: int) -> Decimal:
    chars = max(0, characters)
    return ((Decimal(chars) * TRANSLATE_RATE_PER_1K) / THOUSAND).quantize(Decimal("0.000001"))


def embedding_cost_inr(input_tokens: int) -> Decimal:
    """Compute exact pre-tax INR cost for EmbeddingGemma 2 (INR 2.00 / 1M input tokens)."""
    tokens = max(0, input_tokens)
    return ((Decimal(tokens) * EMBEDDING_INPUT_RATE) / MILLION).quantize(Decimal("0.000001"))


def record_embedding_usage(
    db: Session,
    *,
    input_tokens: int,
    provider: str = "sarvam_token_factory",
    model: str = "embeddinggemma-2",
    cfg: GappaSettings = gappa_settings,
) -> AiMonthlyUsage:
    """Atomically reserve and settle actual embedding token spend in PostgreSQL."""
    actual_cost = embedding_cost_inr(input_tokens)
    month_key, _soft = reserve_budget(
        db,
        provider=provider,
        model=model,
        max_cost_inr=actual_cost,
        cfg=cfg,
    )
    return settle_budget(
        db,
        month=month_key,
        provider=provider,
        model=model,
        reserved_cost_inr=actual_cost,
        input_tokens=input_tokens,
        cached_tokens=0,
        output_tokens=0,
        actual_cost_inr=actual_cost,
    )


def _get_or_create_locked_row(
    db: Session, *, month: str, provider: str, model: str
) -> AiMonthlyUsage:
    row = db.scalar(
        select(AiMonthlyUsage)
        .where(
            AiMonthlyUsage.month == month,
            AiMonthlyUsage.provider == provider,
            AiMonthlyUsage.model == model,
        )
        .with_for_update()
    )
    if row is None:
        row = AiMonthlyUsage(
            month=month,
            provider=provider,
            model=model,
            input_tokens=0,
            cached_tokens=0,
            output_tokens=0,
            translated_characters=0,
            audio_seconds=0,
            estimated_cost_inr=Decimal("0.000000"),
            reserved_cost_inr=Decimal("0.000000"),
        )
        db.add(row)
        db.flush()
    return row


def get_monthly_budget_summary(
    db: Session,
    *,
    month: str | None = None,
    cfg: GappaSettings = gappa_settings,
) -> GappaBudgetSummaryOut:
    m = month or current_month_key()
    row = db.execute(
        select(
            func.coalesce(func.sum(AiMonthlyUsage.estimated_cost_inr), Decimal(0)),
            func.coalesce(func.sum(AiMonthlyUsage.reserved_cost_inr), Decimal(0)),
            func.coalesce(func.sum(AiMonthlyUsage.translated_characters), 0),
        ).where(AiMonthlyUsage.month == m)
    ).one()
    est = Decimal(row[0]).quantize(Decimal("0.000001"))
    res = Decimal(row[1]).quantize(Decimal("0.000001"))
    chars = int(row[2])
    total = est + res
    return GappaBudgetSummaryOut(
        month=m,
        estimated_cost_inr=est,
        reserved_cost_inr=res,
        total_committed_inr=total,
        monthly_limit_inr=cfg.gappa_monthly_limit_inr,
        soft_alert_inr=cfg.gappa_soft_alert_inr,
        soft_alert_triggered=total >= cfg.gappa_soft_alert_inr,
        hard_limit_reached=total >= cfg.gappa_monthly_limit_inr,
        translated_characters=chars,
        translation_char_limit=cfg.gappa_monthly_translation_chars,
    )


def reserve_budget(
    db: Session,
    *,
    provider: str,
    model: str,
    max_cost_inr: Decimal,
    planned_translation_chars: int = 0,
    month: str | None = None,
    cfg: GappaSettings = gappa_settings,
) -> tuple[str, bool]:
    """Atomically reserve worst-case request cost; raises 429 on hard limit breach."""
    m = month or current_month_key()
    row = _get_or_create_locked_row(db, month=m, provider=provider, model=model)
    summary = get_monthly_budget_summary(db, month=m, cfg=cfg)

    if summary.total_committed_inr + max_cost_inr > cfg.gappa_monthly_limit_inr:
        raise AppError(
            429,
            "GAPPA_BUDGET_LIMIT_REACHED",
            f"Monthly AI budget limit (INR {cfg.gappa_monthly_limit_inr} pre-tax) reached.",
        )

    if (
        planned_translation_chars > 0
        and summary.translated_characters + planned_translation_chars
        > cfg.gappa_monthly_translation_chars
    ):
        raise AppError(
            429,
            "GAPPA_TRANSLATION_QUOTA_REACHED",
            (
                f"Monthly Devanagari Konkani translation quota "
                f"({cfg.gappa_monthly_translation_chars} chars) exhausted."
            ),
        )

    row.reserved_cost_inr = (row.reserved_cost_inr + max_cost_inr).quantize(Decimal("0.000001"))
    db.flush()
    soft_alert = (summary.total_committed_inr + max_cost_inr) >= cfg.gappa_soft_alert_inr
    return m, soft_alert


def settle_budget(
    db: Session,
    *,
    month: str,
    provider: str,
    model: str,
    reserved_cost_inr: Decimal,
    input_tokens: int,
    cached_tokens: int,
    output_tokens: int,
    translated_characters: int = 0,
    actual_cost_inr: Decimal | None = None,
) -> AiMonthlyUsage:
    """Release reservation and record actual returned provider usage."""
    row = _get_or_create_locked_row(db, month=month, provider=provider, model=model)
    cost = (
        actual_cost_inr
        if actual_cost_inr is not None
        else glm_cost_inr(input_tokens, cached_tokens, output_tokens)
        + translate_cost_inr(translated_characters)
    )
    row.reserved_cost_inr = max(
        Decimal("0.000000"),
        (row.reserved_cost_inr - reserved_cost_inr).quantize(Decimal("0.000001")),
    )
    row.input_tokens += max(0, input_tokens)
    row.cached_tokens += max(0, cached_tokens)
    row.output_tokens += max(0, output_tokens)
    row.translated_characters += max(0, translated_characters)
    row.estimated_cost_inr = (row.estimated_cost_inr + cost).quantize(Decimal("0.000001"))
    db.flush()
    return row


def release_reservation(
    db: Session,
    *,
    month: str,
    provider: str,
    model: str,
    reserved_cost_inr: Decimal,
) -> None:
    row = _get_or_create_locked_row(db, month=month, provider=provider, model=model)
    row.reserved_cost_inr = max(
        Decimal("0.000000"),
        (row.reserved_cost_inr - reserved_cost_inr).quantize(Decimal("0.000001")),
    )
    db.flush()
