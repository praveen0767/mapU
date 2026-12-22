from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.core import database
from mapu_api.core.config import settings
from mapu_api.core.metrics import ops_metrics
from mapu_api.core.preflight import validate_runtime_configuration
from mapu_api.modules.access_control.dependencies import require_any_role
from mapu_api.modules.gappa.config import gappa_settings
from mapu_api.modules.gappa.models import AiMonthlyUsage
from mapu_api.modules.gappa.retrieval import inspect_qdrant_rag_state
from mapu_api.modules.identity.dependencies import AuthContext

router = APIRouter()
ops_router = APIRouter(prefix="/ops", tags=["operations"])


def _qdrant_dependency_summary() -> dict[str, Any]:
    state = inspect_qdrant_rag_state()
    if not state.configured:
        status = "unconfigured"
    elif not state.reachable:
        status = "unavailable"
    else:
        status = "ok"
    return {
        "status": status,
        "reachable": state.reachable,
        "collection_exists": state.collection_exists,
        "points_count": state.points_count,
        "vector_count": state.points_count,
        "embedding_provider_configured": state.embedding_provider_configured,
        "embedding_request_successful": state.embedding_request_successful,
        "rag_operational": state.rag_operational,
        "rag_status": state.rag_status,
    }


def _pool_status() -> dict[str, int | str]:
    engine = database.engine
    if engine is None:
        return {"status": "unconfigured"}
    pool = engine.pool
    result: dict[str, int | str] = {"status": "ok"}
    for attr in ("size", "checkedin", "checkedout", "overflow"):
        fn = getattr(pool, attr, None)
        if callable(fn):
            try:
                result[attr] = int(fn())
            except (AttributeError, TypeError, ValueError):
                result[attr] = -1
    return result


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def ready() -> dict[str, Any]:
    if not database.check_database():
        raise HTTPException(
            status_code=503, detail={"status": "not_ready", "dependency": "database"}
        )

    config_errors = validate_runtime_configuration()
    provider_name = gappa_settings.active_provider_name
    ai_status = "configured" if provider_name != "unconfigured" else "unconfigured"

    return {
        "status": "ready",
        "database": "ok",
        "dependencies": {
            "database": {"status": "ok"},
            "qdrant": _qdrant_dependency_summary(),
            "ai_provider": {
                "status": ai_status,
                "provider": provider_name,
                "llm_configured": gappa_settings.has_sarvam_key or gappa_settings.has_anthropic_key,
                "embedding_provider": gappa_settings.active_embedding_provider,
                "embedding_model": gappa_settings.active_embedding_model,
                "embedding_configured": gappa_settings.has_embedding_key,
                "gappa_enabled": gappa_settings.gappa_enabled,
            },
            "config": {
                "status": "ok" if not config_errors else "degraded",
                "environment": settings.environment,
            },
        },
    }


@ops_router.get("/metrics")
def operational_metrics(
    _auth: AuthContext = Depends(require_any_role("ADMIN", "AUDITOR")),
    db: Session = Depends(database.get_db),
) -> dict[str, Any]:
    """Bounded operational metrics endpoint for authorised Admin/Auditor roles only."""
    month_key = datetime.now(UTC).strftime("%Y-%m")
    spent_val, reserved_val = db.execute(
        select(
            func.coalesce(func.sum(AiMonthlyUsage.estimated_cost_inr), Decimal(0)),
            func.coalesce(func.sum(AiMonthlyUsage.reserved_cost_inr), Decimal(0)),
        ).where(AiMonthlyUsage.month == month_key)
    ).one()

    limit_inr = float(gappa_settings.gappa_monthly_limit_inr)
    spent_inr = float(spent_val or 0)
    reserved_inr = float(reserved_val or 0)
    utilization_pct = round(((spent_inr + reserved_inr) / limit_inr) * 100, 2) if limit_inr else 0.0

    return {
        "environment": settings.environment,
        "metrics": ops_metrics.snapshot(),
        "database_pool": _pool_status(),
        "gappa_budget": {
            "month": month_key,
            "spent_inr": round(spent_inr, 4),
            "reserved_inr": round(reserved_inr, 4),
            "limit_inr": limit_inr,
            "utilization_pct": utilization_pct,
        },
        "dependencies": {
            "qdrant": _qdrant_dependency_summary()["status"],
            "ai_provider": gappa_settings.active_provider_name,
        },
    }
