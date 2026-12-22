"""GAPPA FastAPI router — status, budget ledger, chat, and feedback."""

from datetime import UTC, datetime, time

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.core.database import get_db
from mapu_api.core.errors import AppError, get_request_id
from mapu_api.modules.access_control.dependencies import (
    get_authorized_constituency_ids,
    require_any_role,
    require_permission,
)
from mapu_api.modules.access_control.policy import (
    PERM_GEOGRAPHY_READ,
    ROLE_ADMIN,
    ROLE_RESEARCHER,
)
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.gappa.budget import get_monthly_budget_summary
from mapu_api.modules.gappa.config import gappa_settings
from mapu_api.modules.gappa.orchestrator import run_gappa_chat
from mapu_api.modules.gappa.retrieval import inspect_qdrant_rag_state
from mapu_api.modules.gappa.schemas import (
    GappaBudgetSummaryOut,
    GappaChatRequest,
    GappaChatResponse,
    GappaFeedbackRequest,
    GappaStatusOut,
)
from mapu_api.modules.identity.dependencies import AuthContext, get_current_auth
from mapu_api.modules.intelligence.router import _scope_booths, _validate_period
from mapu_api.modules.organisation.models import AuditEvent

router = APIRouter(prefix="/gappa", tags=["GAPPA Copilot"])

_analytics_dependencies = [
    Depends(require_permission(PERM_GEOGRAPHY_READ)),
    Depends(require_any_role(ROLE_ADMIN, ROLE_RESEARCHER)),
]


@router.get("/status", response_model=GappaStatusOut, dependencies=_analytics_dependencies)
def gappa_status(_auth: AuthContext = Depends(get_current_auth)) -> GappaStatusOut:
    qdrant = inspect_qdrant_rag_state()
    llm_configured = gappa_settings.has_sarvam_key or gappa_settings.has_anthropic_key
    return GappaStatusOut(
        enabled=gappa_settings.gappa_enabled,
        provider=gappa_settings.active_provider_name,
        provider_configured=llm_configured,
        llm_provider_configured=llm_configured,
        embedding_provider_configured=qdrant.embedding_provider_configured,
        embedding_provider=qdrant.embedding_provider,
        embedding_model=qdrant.embedding_model,
        embedding_request_successful=qdrant.embedding_request_successful,
        model=gappa_settings.gappa_model,
        retrieval_backend="qdrant" if qdrant.rag_operational else "local_allowlisted_index",
        qdrant_configured=qdrant.configured,
        qdrant_reachable=qdrant.reachable,
        qdrant_collection=qdrant.collection_name,
        qdrant_collection_exists=qdrant.collection_exists,
        qdrant_points_count=qdrant.points_count,
        rag_operational=qdrant.rag_operational,
        rag_status=qdrant.rag_status,
        translation_configured=gappa_settings.has_sarvam_key,
        supported_languages=["en", "kok", "hi"],
        monthly_limit_inr=gappa_settings.gappa_monthly_limit_inr,
        soft_alert_inr=gappa_settings.gappa_soft_alert_inr,
    )


@router.get(
    "/budget",
    response_model=GappaBudgetSummaryOut,
    dependencies=_analytics_dependencies,
)
def gappa_budget(db: Session = Depends(get_db)) -> GappaBudgetSummaryOut:
    return get_monthly_budget_summary(db)


@router.post(
    "/chat",
    response_model=GappaChatResponse,
    dependencies=_analytics_dependencies,
)
def gappa_chat(
    payload: GappaChatRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> GappaChatResponse:
    if not gappa_settings.gappa_enabled:
        raise AppError(503, "GAPPA_DISABLED", "GAPPA assistant is currently disabled.")

    # Persistent PostgreSQL-backed per-user daily request limit
    day_start = datetime.combine(datetime.now(UTC).date(), time.min, tzinfo=UTC)
    today_count = int(
        db.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(
                AuditEvent.actor_user_id == auth.user.id,
                AuditEvent.action == "gappa.chat",
                AuditEvent.occurred_at >= day_start,
            )
        )
        or 0
    )
    if today_count >= gappa_settings.gappa_rate_limit:
        raise AppError(
            429,
            "GAPPA_RATE_LIMITED",
            f"Daily GAPPA query limit ({gappa_settings.gappa_rate_limit}) reached.",
        )

    _validate_period(payload.context.period_start, payload.context.period_end, "period")
    allowed_booths, scoped_booths = _scope_booths(
        db, auth, payload.context.constituency_id, payload.context.booth_id
    )
    allowed_constituencies = get_authorized_constituency_ids(auth)

    response = run_gappa_chat(
        db,
        payload=payload,
        authorized_booth_ids=allowed_booths,
        authorized_constituency_ids=allowed_constituencies,
        scoped_booth_ids=scoped_booths,
        actor_roles=frozenset(auth.roles),
    )
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="gappa.chat",
        target_type="constituency" if payload.context.constituency_id else "scope",
        target_id=payload.context.constituency_id,
        outcome="denied" if response.provider_mode == "refused_safety" else "success",
        request_id=get_request_id(request),
    )
    db.commit()
    return response


@router.post("/feedback")
def gappa_feedback(
    payload: GappaFeedbackRequest,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action=f"gappa.feedback.{payload.rating}",
        target_type="gappa",
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()
    return {"status": "recorded"}


@router.get("/knowledge-documents")
def list_knowledge_documents(_auth: AuthContext = Depends(get_current_auth)) -> dict:
    """Return the approved non-personal document library and live Qdrant indexing status."""
    from pathlib import Path

    from mapu_api.modules.gappa.retrieval import (
        _DOC_CATEGORIES,
        APPROVED_DOC_ALLOWLIST,
        inspect_qdrant_rag_state,
    )

    qdrant_state = inspect_qdrant_rag_state(gappa_settings)
    repo_root = Path(__file__).resolve().parents[5]
    docs = []
    for rel in APPROVED_DOC_ALLOWLIST:
        p = repo_root / rel
        exists = p.is_file()
        docs.append(
            {
                "path": rel,
                "title": p.stem.replace("-", " ").replace("_", " ").title(),
                "category": _DOC_CATEGORIES.get(rel, "documentation"),
                "file_present": exists,
                "size_bytes": p.stat().st_size if exists else 0,
                "qdrant_indexed": qdrant_state.rag_operational,
                "collection": qdrant_state.collection_name,
            }
        )
    return {
        "rag_status": qdrant_state.rag_status,
        "rag_operational": qdrant_state.rag_operational,
        "qdrant_reachable": qdrant_state.reachable,
        "collection": qdrant_state.collection_name,
        "points_count": qdrant_state.points_count,
        "embedding_model": gappa_settings.sarvam_embedding_model,
        "documents": docs,
    }
