"""Allowlisted, Pydantic-validated cross-data Intelligence tools for GAPPA.

All numeric values come exclusively from existing Phase 4A Python Intelligence services.
No arbitrary SQL or raw response access is permitted.
"""

from datetime import date
from typing import Literal
from uuid import UUID

import httpx
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.modules.gappa.config import gappa_settings
from mapu_api.modules.gappa.provider import ProviderRequestError, ProviderUnconfiguredError
from mapu_api.modules.gappa.retrieval import (
    DEFAULT_KNOWLEDGE_INDEX,
    inspect_qdrant_rag_state,
    search_qdrant_live,
)
from mapu_api.modules.gappa.schemas import (
    GappaCitationItem,
    GappaMetricItem,
)
from mapu_api.modules.governance.service import get_data_source_status, get_governance_summary
from mapu_api.modules.imports.service import get_import_quality_summary
from mapu_api.modules.intelligence.domain.metrics import METRIC_DEFINITIONS
from mapu_api.modules.intelligence.registry_service import (
    constituency_ids_for_booths,
    get_booth_registry,
    get_constituency_overview,
)
from mapu_api.modules.intelligence.services import (
    get_community_issues_report,
    get_elector_summary_report,
    get_evidence_based_insights,
    get_historical_context_report,
    get_operational_coverage_report,
)
from mapu_api.modules.organisation.models import Booth
from mapu_api.modules.questionnaires.models import Question, SurveyVersion
from mapu_api.modules.questionnaires.workflow import derive_workflow_config

ALLOWED_TOOLS = frozenset(
    {
        "get_operational_overview",
        "get_booth_coverage",
        "get_assignment_progress",
        "get_survey_completion",
        "get_community_issue_aggregates",
        "compare_operational_metrics",
        "get_metric_definition",
        "get_historical_context_status",
        "get_elector_summary",
        "get_constituency_overview",
        "get_booth_registry",
        "get_data_source_status",
        "get_import_quality",
        "get_governance_summary",
        "search_approved_documents",
    }
)

# Tool -> (data domain, retrieval source) used for transparent tool traces.
TOOL_DOMAINS: dict[str, tuple[str, str]] = {
    "get_operational_overview": ("operational_coverage", "python_intelligence"),
    "get_booth_coverage": ("operational_coverage", "python_intelligence"),
    "get_assignment_progress": ("assignment_coverage", "python_intelligence"),
    "get_survey_completion": ("survey_completion", "python_intelligence"),
    "compare_operational_metrics": ("operational_coverage", "python_intelligence"),
    "get_community_issue_aggregates": ("aggregated_research", "python_intelligence"),
    "get_metric_definition": ("metric_definitions", "python_intelligence"),
    "get_historical_context_status": ("historical_elections", "postgresql"),
    "get_elector_summary": ("aggregate_electors", "postgresql"),
    "get_constituency_overview": ("constituency_registry", "postgresql"),
    "get_booth_registry": ("booth_registry", "postgresql"),
    "get_data_source_status": ("data_provenance", "postgresql"),
    "get_import_quality": ("import_batches", "postgresql"),
    "get_governance_summary": ("governance", "postgresql"),
    "search_approved_documents": ("approved_documents", "qdrant"),
}


class ScopeToolArgs(BaseModel):
    constituency_id: UUID | None = None
    booth_id: UUID | None = None
    survey_version_id: UUID | None = None
    period_start: date | None = None
    period_end: date | None = None
    roll_year: int | None = Field(default=None, ge=1950, le=2100)
    roll_type: Literal["draft", "final"] | None = None


class MetricDefArgs(BaseModel):
    metric_id: str | None = Field(default=None, max_length=80)


class DocSearchArgs(BaseModel):
    query: str = Field(min_length=2, max_length=400)
    limit: int = Field(default=3, ge=1, le=6)


def _period_label(start: date | None, end: date | None) -> str:
    if not start and not end:
        return "all_dates"
    return f"{start.isoformat() if start else 'start'}..{end.isoformat() if end else 'end'}"


def execute_allowlisted_tool(
    tool_name: str,
    raw_args: dict,
    *,
    db: Session,
    authorized_booth_ids: set[UUID],
    scoped_booth_ids: set[UUID],
    actor_roles: frozenset[str] = frozenset(),
) -> tuple[list[GappaMetricItem], list[GappaCitationItem], list[str], dict]:
    """Execute a strictly allowlisted analytics or retrieval tool inside user scope."""
    if tool_name not in ALLOWED_TOOLS:
        raise ValueError(f"Tool '{tool_name}' is not in GAPPA allowlist.")

    metrics_out: list[GappaMetricItem] = []
    citations_out: list[GappaCitationItem] = []
    limitations_out: list[str] = []

    if tool_name in (
        "get_operational_overview",
        "get_booth_coverage",
        "get_assignment_progress",
        "get_survey_completion",
        "compare_operational_metrics",
    ):
        args = ScopeToolArgs.model_validate(raw_args)
        report = get_operational_coverage_report(
            db,
            authorized_booth_ids=authorized_booth_ids,
            scoped_booth_ids=scoped_booth_ids,
            constituency_id=args.constituency_id,
            start=args.period_start,
            end=args.period_end,
            limit=25,
            offset=0,
        )
        filter_ids: set[str] | None = None
        if tool_name == "get_assignment_progress":
            filter_ids = {
                "references_assigned_share",
                "unassigned_references",
                "pending_assignments",
                "declined_consent_share",
            }
        elif tool_name == "get_survey_completion":
            filter_ids = {"visit_1_progress", "visit_2_progress", "completed_submissions"}

        p_label = _period_label(args.period_start, args.period_end)
        for m in report.summary_metrics:
            if filter_ids is not None and m.metric_id not in filter_ids:
                continue
            defn = METRIC_DEFINITIONS.get(m.metric_id)
            metrics_out.append(
                GappaMetricItem(
                    metric_id=m.metric_id,
                    label=defn.label if defn else m.metric_id,
                    value=round(m.ratio * 100, 1) if m.ratio is not None else None,
                    unit="percent" if m.ratio is not None else "count",
                    numerator=m.numerator,
                    denominator=m.denominator,
                    status="suppressed" if m.suppressed else "available",
                    period=p_label,
                    suppression_reason=m.suppression_reason,
                )
            )
            citations_out.append(
                GappaCitationItem(
                    evidence_id=f"metric:{m.metric_id}",
                    title=defn.label if defn else m.metric_id,
                    source_type="intelligence_metric",
                    metric_id=m.metric_id,
                    period=p_label,
                )
            )
        limitations_out.append(report.limitations)
        raw_payload: dict = {
            "total_booths": report.total_booths,
            "suppressed_cells": report.suppression.suppressed_cell_count
            if report.suppression
            else 0,
        }
        if tool_name in ("get_survey_completion", "get_operational_overview"):
            active_sv = db.scalar(
                select(SurveyVersion)
                .where(SurveyVersion.status == "published")
                .order_by(SurveyVersion.published_at.desc())
            )
            if active_sv is not None:
                active_qs = list(
                    db.scalars(select(Question).where(Question.survey_version_id == active_sv.id))
                )
                wf = derive_workflow_config(active_qs)
                raw_payload["active_questionnaire"] = {
                    "code": active_sv.code,
                    "version_number": active_sv.version_number,
                    "workflow_mode": wf.workflow_mode,
                    "visit_count": wf.visit_count,
                    "requires_visit_2": wf.requires_visit_2,
                }
                if not wf.requires_visit_2:
                    limitations_out.append(
                        f"Active questionnaire {active_sv.code} v{active_sv.version_number} uses a single-visit workflow (Visit 1 only completes the interview; Visit 2 is not required)."
                    )
        if tool_name == "get_booth_coverage":
            booth_rows = []
            for item in report.items[:48]:
                by_id = {m.metric_id: m for m in item.metrics}
                v1 = by_id.get("visit_1_progress")
                comp = by_id.get("completed_submissions")
                booth_rows.append(
                    {
                        "booth_code": item.booth_code,
                        "visit_1_pct": round(v1.ratio * 100, 1)
                        if v1 and not v1.suppressed and v1.ratio is not None
                        else None,
                        "completed_pct": round(comp.ratio * 100, 1)
                        if comp and not comp.suppressed and comp.ratio is not None
                        else None,
                        "suppressed": bool((v1 and v1.suppressed) or (comp and comp.suppressed)),
                    }
                )
            raw_payload["booth_breakdown"] = booth_rows
            ranking_available = any(
                r["completed_pct"] is not None and not r["suppressed"] for r in booth_rows
            )
            raw_payload["ranking_available"] = ranking_available
            if not ranking_available:
                limitations_out.append(
                    "A booth ranking cannot be calculated: no booth has a valid, unsuppressed "
                    "completion denominator (no eligible fieldwork recorded yet)."
                )
                raw_payload["booth_breakdown"] = []
        return (
            metrics_out,
            citations_out,
            limitations_out,
            raw_payload,
        )

    if tool_name == "get_community_issue_aggregates":
        args = ScopeToolArgs.model_validate(raw_args)
        issues = get_community_issues_report(
            db,
            authorized_booth_ids=authorized_booth_ids,
            scoped_booth_ids=scoped_booth_ids,
            constituency_id=args.constituency_id,
            booth_id=args.booth_id,
            survey_version_id=args.survey_version_id,
            start=args.period_start,
            end=args.period_end,
        )
        p_label = _period_label(args.period_start, args.period_end)
        for q in issues.items:
            for cat in q.categories:
                metrics_out.append(
                    GappaMetricItem(
                        metric_id=f"issue:{q.question_key}:{cat.category_code}",
                        label=f"{q.question_key}: {cat.category_label}",
                        value=round(cat.share * 100, 1) if cat.share is not None else None,
                        unit="percent",
                        numerator=cat.count,
                        denominator=q.total_responses,
                        status="suppressed"
                        if (cat.suppressed or q.total_suppressed)
                        else "available",
                        period=p_label,
                        suppression_reason=cat.suppression_reason or q.suppression_reason,
                    )
                )
            citations_out.append(
                GappaCitationItem(
                    evidence_id=f"survey:{q.survey_code}:v{q.survey_version_number}:{q.question_key}",
                    title=f"{q.survey_title} v{q.survey_version_number} — {q.prompt_text}",
                    source_type="intelligence_metric",
                    metric_id="issue_option_share",
                    period=p_label,
                )
            )
        limitations_out.append(issues.limitations)
        return metrics_out, citations_out, limitations_out, {"question_count": len(issues.items)}

    if tool_name in ("get_constituency_overview", "get_booth_registry"):
        args = ScopeToolArgs.model_validate(raw_args)
        allowed_constituencies = constituency_ids_for_booths(db, scoped_booth_ids)
        if tool_name == "get_constituency_overview":
            ov = get_constituency_overview(
                db,
                allowed_constituency_ids=allowed_constituencies,
                constituency_id=args.constituency_id,
            )
            for it in ov.items[:5]:
                metrics_out.append(
                    GappaMetricItem(
                        metric_id=f"registered_polling_stations:{it.code}",
                        label=f"Registered polling stations ({it.code})",
                        value=float(it.booth_count),
                        unit="count",
                        numerator=it.booth_count,
                        status="available",
                        period="registry",
                    )
                )
                citations_out.append(
                    GappaCitationItem(
                        evidence_id=f"registry:{it.code}",
                        title=f"Constituency registry — {it.name}",
                        source_type="database_registry",
                        source_path=it.source_reference,
                        scope=it.code,
                    )
                )
            limitations_out.append(ov.limitations)
            return metrics_out, citations_out, limitations_out, ov.model_dump(mode="json")

        reg = get_booth_registry(
            db,
            allowed_constituency_ids=allowed_constituencies,
            constituency_id=args.constituency_id,
            limit=100,
        )
        s = reg.summary
        metrics_out.extend(
            [
                GappaMetricItem(
                    metric_id="registered_polling_stations",
                    label="Registered polling stations",
                    value=float(s.total),
                    unit="count",
                    numerator=s.total,
                    status="available" if s.total else "unavailable",
                    period="registry",
                ),
                GappaMetricItem(
                    metric_id="booths_with_source_reference",
                    label="Booths with a source reference",
                    value=float(s.with_source_reference),
                    unit="count",
                    numerator=s.with_source_reference,
                    denominator=s.total,
                    status="available" if s.total else "unavailable",
                    period="registry",
                ),
                GappaMetricItem(
                    metric_id="booths_with_verified_coordinates",
                    label="Booths with verified coordinates",
                    value=None,
                    unit="count",
                    numerator=None,
                    denominator=s.total,
                    status="unavailable",
                    period="registry",
                    suppression_reason="No verified polling-station coordinates are stored.",
                ),
            ]
        )
        citations_out.append(
            GappaCitationItem(
                evidence_id="registry:booths",
                title="Polling-station (booth) registry",
                source_type="database_registry",
                section=f"{s.total} records",
            )
        )
        limitations_out.append(
            "Booth-level elector aggregates, coordinates and location descriptions are not stored."
        )
        payload = {
            "summary": s.model_dump(mode="json"),
            "unavailable_fields": reg.unavailable_fields,
            "booths": [f"{b.code} {b.display_name}" for b in reg.items],
            "registry_total": reg.total,
        }
        return metrics_out, citations_out, limitations_out, payload

    if tool_name == "get_import_quality":
        allowed_constituencies = constituency_ids_for_booths(db, scoped_booth_ids)
        iq = get_import_quality_summary(db, allowed_constituency_ids=allowed_constituencies)
        citations_out.append(
            GappaCitationItem(
                evidence_id="imports:quality",
                title=f"Import Batch Ledger ({iq.total_batches} batch(es))",
                source_type="data_governance",
                section=f"completed={iq.completed_batches}, failed={iq.failed_batches}",
            )
        )
        return metrics_out, citations_out, limitations_out, iq.model_dump(mode="json")

    if tool_name == "get_data_source_status":
        allowed_constituencies = constituency_ids_for_booths(db, scoped_booth_ids)
        ds = get_data_source_status(db, allowed_constituency_ids=allowed_constituencies)
        for d in ds.datasets:
            citations_out.append(
                GappaCitationItem(
                    evidence_id=f"dataset:{d.dataset_id}",
                    title=f"{d.name} ({d.status})",
                    source_type="data_governance",
                    section=d.verification_status,
                    scope=d.geographic_level,
                )
            )
        limitations_out.append(ds.import_pipeline)
        limitations_out.append(ds.freshness_policy)
        return metrics_out, citations_out, limitations_out, ds.model_dump(mode="json")

    if tool_name == "get_governance_summary":
        if "ADMIN" not in actor_roles:
            limitations_out.append(
                "Governance summaries are restricted to administrators; no data was returned."
            )
            return metrics_out, citations_out, limitations_out, {"status": "denied"}
        allowed_constituencies = constituency_ids_for_booths(db, scoped_booth_ids)
        gov = get_governance_summary(db, allowed_constituency_ids=allowed_constituencies)
        citations_out.append(
            GappaCitationItem(
                evidence_id="governance:summary",
                title="Governance & oversight summary",
                source_type="data_governance",
            )
        )
        return metrics_out, citations_out, limitations_out, gov.model_dump(mode="json")

    if tool_name == "get_elector_summary":
        args = ScopeToolArgs.model_validate(raw_args)
        allowed_constituencies: set[UUID] = set()
        if scoped_booth_ids:
            allowed_constituencies = set(
                db.scalars(select(Booth.constituency_id).where(Booth.id.in_(scoped_booth_ids)))
            )
        summary = get_elector_summary_report(
            db,
            allowed_constituency_ids=allowed_constituencies,
            constituency_id=args.constituency_id,
            roll_year=args.roll_year,
            roll_type=args.roll_type,
        )
        limitations_out.append(summary.limitations)
        if summary.latest is not None:
            latest = summary.latest
            roll_label = (
                latest.publication_date or f"{latest.roll_type.title()} Roll {latest.roll_year}"
            )
            metrics_out.extend(
                [
                    GappaMetricItem(
                        metric_id="registered_electors_total",
                        label=f"Registered Electors ({roll_label})",
                        value=float(latest.total_electors),
                        unit="count",
                        numerator=latest.total_electors,
                        denominator=latest.total_electors,
                        status="available",
                        period=roll_label,
                    ),
                    GappaMetricItem(
                        metric_id="registered_electors_male",
                        label=f"Male Electors ({roll_label})",
                        value=float(latest.male_electors),
                        unit="count",
                        numerator=latest.male_electors,
                        denominator=latest.total_electors,
                        status="available",
                        period=roll_label,
                    ),
                    GappaMetricItem(
                        metric_id="registered_electors_female",
                        label=f"Female Electors ({roll_label})",
                        value=float(latest.female_electors),
                        unit="count",
                        numerator=latest.female_electors,
                        denominator=latest.total_electors,
                        status="available",
                        period=roll_label,
                    ),
                    GappaMetricItem(
                        metric_id="registered_electors_third_gender",
                        label=f"Third Gender Electors ({roll_label})",
                        value=float(latest.third_gender_electors),
                        unit="count",
                        numerator=latest.third_gender_electors,
                        denominator=latest.total_electors,
                        status="available",
                        period=roll_label,
                    ),
                ]
            )
            citations_out.append(
                GappaCitationItem(
                    evidence_id=f"elector_summary:{latest.constituency_code}:{latest.roll_type}:{latest.roll_year}",
                    title=f"{latest.publisher} — {roll_label} ({latest.constituency_name})",
                    source_type="intelligence_metric",
                    section=f"{latest.verification_status} | sha256:{latest.source_sha256[:12]}",
                    source_path=latest.source_url,
                    period=roll_label,
                    scope=latest.constituency_code,
                )
            )
        return metrics_out, citations_out, limitations_out, summary.model_dump(mode="json")

    if tool_name == "get_historical_context_status":
        args = ScopeToolArgs.model_validate(raw_args)
        hc = get_historical_context_report(
            db,
            constituency_id=args.constituency_id,
            booth_id=args.booth_id,
            scoped_booth_ids=scoped_booth_ids,
        )
        citations_out.append(
            GappaCitationItem(
                evidence_id="historical:context",
                title=f"Historical Context ({hc.status})",
                source_type="historical_context",
                period=hc.observation_period,
            )
        )
        if hc.status == "unavailable":
            limitations_out.append(hc.reason)
        return metrics_out, citations_out, limitations_out, hc.model_dump(mode="json")

    if tool_name == "get_metric_definition":
        args = MetricDefArgs.model_validate(raw_args)
        defs = (
            [METRIC_DEFINITIONS[args.metric_id]]
            if args.metric_id and args.metric_id in METRIC_DEFINITIONS
            else list(METRIC_DEFINITIONS.values())[:5]
        )
        for d in defs:
            citations_out.append(
                GappaCitationItem(
                    evidence_id=f"metric_def:{d.metric_id}",
                    title=d.label,
                    source_type="intelligence_metric",
                    metric_id=d.metric_id,
                )
            )
        return (
            metrics_out,
            citations_out,
            limitations_out,
            {"definitions": [{"metric_id": d.metric_id, "definition": d.definition} for d in defs]},
        )

    # search_approved_documents: prefer live Qdrant vector search when operational
    args = DocSearchArgs.model_validate(raw_args)
    qdrant_state = inspect_qdrant_rag_state(gappa_settings)
    retrieval_mode = "local_allowlisted_fallback"
    embedding_tokens = 0
    chunks = []

    if (
        qdrant_state.reachable
        and qdrant_state.collection_exists
        and qdrant_state.points_count > 0
        and gappa_settings.has_sarvam_key
    ):
        try:
            chunks, emb_usage = search_qdrant_live(
                args.query,
                db=db,
                limit=args.limit,
                cfg=gappa_settings,
            )
            retrieval_mode = "qdrant_live"
            embedding_tokens = emb_usage.input_tokens
        except (ProviderUnconfiguredError, ProviderRequestError, httpx.HTTPError) as exc:
            limitations_out.append(
                f"Live Qdrant vector retrieval unavailable ({exc}); fell back to local allowlisted index."
            )
            chunks = DEFAULT_KNOWLEDGE_INDEX.search_local(args.query, limit=args.limit)
    else:
        if qdrant_state.rag_status != "operational":
            limitations_out.append(
                f"Live Qdrant vector retrieval not active (status={qdrant_state.rag_status}); "
                "using local allowlisted document index."
            )
        chunks = DEFAULT_KNOWLEDGE_INDEX.search_local(args.query, limit=args.limit)

    for ch in chunks:
        citations_out.append(
            GappaCitationItem(
                evidence_id=f"doc:{ch.chunk_id}",
                title=ch.title,
                source_type="approved_document",
                section=ch.section,
                source_path=ch.source_path,
            )
        )
    return (
        metrics_out,
        citations_out,
        limitations_out,
        {
            "retrieval_mode": retrieval_mode,
            "embedding_input_tokens": embedding_tokens,
            "chunks": [
                {
                    "chunk_id": c.chunk_id,
                    "title": c.title,
                    "section": c.section,
                    "source_path": c.source_path,
                    "score": c.score,
                    "excerpt": c.content[:360],
                }
                for c in chunks
            ],
        },
    )


def fetch_evidence_insights_summary(
    db: Session,
    *,
    authorized_booth_ids: set[UUID],
    scoped_booth_ids: set[UUID],
    constituency_id: UUID | None,
    booth_id: UUID | None,
    survey_version_id: UUID | None,
    period_start: date | None,
    period_end: date | None,
) -> list[dict]:
    res = get_evidence_based_insights(
        db,
        authorized_booth_ids=authorized_booth_ids,
        scoped_booth_ids=scoped_booth_ids,
        constituency_id=constituency_id,
        booth_id=booth_id,
        survey_version_id=survey_version_id,
        start=period_start,
        end=period_end,
    )
    return [item.model_dump(mode="json") for item in res.items]
