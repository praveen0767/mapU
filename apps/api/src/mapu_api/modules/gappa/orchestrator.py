"""GAPPA cross-data conversational orchestrator."""

import json
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from mapu_api.modules.gappa.budget import (
    glm_cost_inr,
    release_reservation,
    reserve_budget,
    settle_budget,
    translate_cost_inr,
)
from mapu_api.modules.gappa.config import GappaSettings, gappa_settings
from mapu_api.modules.gappa.prompts import GOA_SYSTEM_PROMPT
from mapu_api.modules.gappa.provider import (
    ProviderRequestError,
    ProviderUnconfiguredError,
    ReasoningProviderPort,
    SarvamTokenFactoryAdapter,
    SarvamTranslateAdapter,
    TranslationProviderPort,
)
from mapu_api.modules.gappa.safety import (
    check_message_safety,
    redact_secrets,
    validate_ui_action,
)
from mapu_api.modules.gappa.schemas import (
    DataStatus,
    GappaChatRequest,
    GappaChatResponse,
    GappaCitationItem,
    GappaMetricItem,
    GappaToolTrace,
    GappaUiAction,
    SupportedLocale,
)
from mapu_api.modules.gappa.tools import TOOL_DOMAINS, execute_allowlisted_tool

_REFUSAL_MESSAGES: dict[SupportedLocale, str] = {
    "en": (
        "I cannot assist with individual voter profiles, electoral-roll lookups, raw survey "
        "answers, arbitrary SQL, or bypassing permissions. I can help with authorised aggregate "
        "operational coverage, community-issue summaries, and reporting methodology."
    ),
    "hi": (
        "मैं व्यक्तिगत मतदाता प्रोफ़ाइल, मतदाता सूची खोज, कच्चे सर्वेक्षण उत्तर या अनुमतियों को "
        "बाईपास करने में सहायता नहीं कर सकता। मैं केवल अधिकृत समग्र परिचालन कवरेज, सामुदायिक "
        "मुद्दों और रिपोर्टिंग कार्यप्रणाली में मदद कर सकता हूँ।"
    ),
    "kok": (
        "हांव वैयक्तिक मतदार प्रोफायल, मतदार यादी सोद, कच्चे सर्वेक्षण जापो वा परवानग्यो "
        "उल्लंघन करपाक मदत करूंक शकना. हांव फक्त अधिकृत समग्र परिचालन कवरेज, समाजिक मुद्दे "
        "आनी रिपोर्टिंग पद्दती विशीं मदत करूंक शकता."
    ),
}

_FOLLOWUPS: dict[SupportedLocale, list[str]] = {
    "en": [
        "Give me an overview of operational coverage",
        "Compare assignment progress and survey completion",
        "Why is historical context unavailable?",
    ],
    "hi": [
        "परिचालन कवरेज का अवलोकन दें",
        "असाइनमेंट प्रगति और सर्वेक्षण पूर्णता की तुलना करें",
        "ऐतिहासिक संदर्भ अनुपलब्ध क्यों है?",
    ],
    "kok": [
        "परिचालन कवरेजाचो नियाळ दियात",
        "नेमणूक प्रगती आनी सर्वेक्षण पूर्णता हांची तुळणा करात",
        "ऐतिहासिक संदर्भ कित्याक उपलब्ध ना?",
    ],
}


def classify_tools(message: str) -> list[str]:
    """Deterministically route the user question to allowlisted cross-data tools."""
    q = message.lower()
    selected: list[str] = []

    if any(
        k in q
        for k in (
            "elector",
            "registered voter",
            "voter count",
            "draft roll",
            "final roll",
            "male voter",
            "female voter",
            "मतदार",
            "नोंदणीकृत",
        )
    ):
        selected.append("get_elector_summary")
    if any(
        k in q
        for k in (
            "how many booth",
            "polling station",
            "polling-station",
            "booth registry",
            "registry",
            "registered booth",
            "list of booth",
            "show the booth",
            "booth count",
            "booth name",
            "मतदान केंद्र",
            "कितने बूथ",
            "कितले बूथ",
        )
    ) or (
        "booth" in q
        and any(w in q for w in ("list", "first ", "all ", "names", "roster", "directory"))
    ):
        selected.append("get_booth_registry")
    if any(
        k in q
        for k in (
            "constituency overview",
            "overview of mandrem",
            "about mandrem",
            "constituency profile",
            "unavailable field",
            "aggregate field",
            "booth-level aggregate",
            "booth level aggregate",
            "coordinates",
        )
    ):
        selected.append("get_constituency_overview")
    if any(
        k in q
        for k in (
            "import",
            "batch",
            "last successful",
            "latest successful",
            "failing validation",
        )
    ):
        selected.append("get_import_quality")
    if any(
        k in q
        for k in (
            "data source",
            "dataset",
            "provisional",
            "provenance",
            "data quality",
            "data-quality",
            "quality issue",
            "validation",
            "freshness",
            "last updated",
            "when was",
            "unavailable source",
        )
    ):
        selected.append("get_data_source_status")
    if any(
        k in q
        for k in ("governance", "audit", "mfa", "access control", "policy", "suppression threshold")
    ):
        selected.append("get_governance_summary")
    if any(
        k in q
        for k in (
            "historical",
            "form 20",
            "election",
            "2022",
            "2017",
            "2012",
            "voted",
            "votes polled",
            "turnout",
            "ऐतिहासिक",
            "मतदान",
            "aitihasik",
            "itihaas",
        )
    ):
        selected.append("get_historical_context_status")
    if any(
        k in q
        for k in (
            "issue",
            "community",
            "feedback",
            "मुद्दे",
            "सामुदायिक",
            "समाजिक",
            "mudde",
            "samajik",
            "samasya",
            "udak",
            "raste",
        )
    ) and not any(k in q for k in ("data-quality", "data quality", "quality issue")):
        selected.append("get_community_issue_aggregates")
    if any(k in q for k in ("compare", "relationship", "तुलना", "तुळणा", "tulna")):
        selected.append("compare_operational_metrics")
    if any(
        k in q
        for k in (
            "lowest",
            "highest",
            "worst",
            "best",
            "rank",
            "booth completion",
            "per booth",
            "which booth",
            "booth-level",
            "कमी",
            "उणे",
        )
    ):
        selected.append("get_booth_coverage")
    if any(k in q for k in ("assign", "pending", "workload", "असाइनमेंट", "नेमणूक", "nemnnuk")):
        selected.append("get_assignment_progress")
    if any(
        k in q for k in ("visit", "completion", "submission", "पूर्णता", "सर्वेक्षण", "purn", "bhet")
    ):
        selected.append("get_survey_completion")
    data_tools_selected = any(
        t in selected
        for t in (
            "get_elector_summary",
            "get_booth_registry",
            "get_data_source_status",
            "get_import_quality",
            "get_constituency_overview",
            "get_governance_summary",
        )
    )
    methodology_keys = (
        "methodology",
        "definition",
        "suppress",
        "n=10",
        "meaning",
        "कार्यप्रणाली",
        "पद्दत",
        "paddat",
        "niyam",
    ) + (() if data_tools_selected else ("source",))
    if any(k in q for k in methodology_keys):
        selected.append("search_approved_documents")
        selected.append("get_metric_definition")
    if (
        not selected
        or any(
            k in q
            for k in (
                "overview",
                "coverage",
                "booth",
                "status",
                "कवरेज",
                "अवलोकन",
                "नियाळ",
                "kitem",
                "kitlem",
                "mahiti",
            )
        )
    ) and (
        "get_operational_overview" not in selected
        and "compare_operational_metrics" not in selected
        and "get_booth_coverage" not in selected
        and not (
            data_tools_selected
            and not any(k in q for k in ("assign", "coverage", "active", "visit", "progress"))
        )
    ):
        selected.insert(0, "get_operational_overview")

    # Deduplicate preserving order and cap at 3 tool calls per turn
    deduped: list[str] = []
    for t in selected:
        if t not in deduped:
            deduped.append(t)
    return deduped[:3]


def _build_deterministic_answer(
    *,
    language: SupportedLocale,
    metrics: list[GappaMetricItem],
    citations: list[GappaCitationItem],
    limitations: list[str],
    tool_payloads: dict[str, dict],
) -> str:
    parts: list[str] = []
    if "get_elector_summary" in tool_payloads:
        es = tool_payloads["get_elector_summary"]
        latest = es.get("latest")
        if es.get("status") == "available" and latest:
            roll_label = latest.get("publication_date") or (
                f"{str(latest.get('roll_type', '')).title()} Roll {latest.get('roll_year')}"
            )
            parts.append(
                f"Official Elector Summary ({latest['constituency_name']}, {roll_label}, "
                f"status={latest['verification_status']}, source={latest['publisher']}): "
                f"Total Registered Electors={latest['total_electors']:,} "
                f"(Male={latest['male_electors']:,}, Female={latest['female_electors']:,}, "
                f"Third Gender={latest['third_gender_electors']:,})."
            )
        else:
            parts.append("Official elector summary is unavailable for the current scope.")

    if metrics:
        visible = [m for m in metrics if m.status == "available"]
        suppressed = [m for m in metrics if m.status == "suppressed"]
        if visible:
            lines = []
            for m in visible[:5]:
                if m.unit == "count":
                    val_str = f"{int(m.value):,}" if m.value is not None else "N/A"
                    lines.append(f"{m.label}: {val_str}")
                else:
                    val_str = f"{m.value}%" if m.value is not None else "N/A"
                    lines.append(f"{m.label}: {val_str} ({m.numerator}/{m.denominator})")
            parts.append("Verified aggregate metrics: " + "; ".join(lines) + ".")
        if suppressed:
            parts.append(
                f"{len(suppressed)} metric(s) are suppressed under the provisional N=10 privacy policy."
            )

    if "get_booth_registry" in tool_payloads:
        br = tool_payloads["get_booth_registry"]
        sm = br.get("summary", {})
        if sm.get("total"):
            parts.append(
                f"Booth registry (PostgreSQL): {sm['total']} registered polling stations, "
                f"{sm['with_source_reference']} with a source reference. Verified coordinates: "
                f"unavailable. Booth-level elector aggregates: unavailable."
            )
        else:
            parts.append("The booth registry has no records in the authorised scope.")

    if "get_constituency_overview" in tool_payloads:
        for it in tool_payloads["get_constituency_overview"].get("items", [])[:3]:
            parts.append(
                f"{it['code']}: {it['booth_count']} booths registered; unavailable fields: "
                f"{', '.join(it.get('unavailable_fields', [])) or 'none'}."
            )

    if "get_import_quality" in tool_payloads:
        iq = tool_payloads["get_import_quality"]
        parts.append(
            f"Import ledger (PostgreSQL): {iq.get('total_batches', 0)} batch(es) "
            f"(completed={iq.get('completed_batches', 0)}, failed={iq.get('failed_batches', 0)}, "
            f"pending_approval={iq.get('pending_approval_batches', 0)}). "
            + (
                f"Latest completed: {iq['last_completed_dataset']} ({iq['last_completed_revision']}) "
                f"at {iq['last_completed_at']}."
                if iq.get("last_completed_at")
                else "No completed import batches recorded yet."
            )
        )

    if "get_data_source_status" in tool_payloads:
        ds = tool_payloads["get_data_source_status"].get("datasets", [])
        parts.append(
            "Data sources: "
            + "; ".join(
                f"{d['name']} — {d['status']} ({d['record_count']} records, {d['verification_status']})"
                for d in ds
            )
            + "."
        )

    if "get_governance_summary" in tool_payloads:
        gv = tool_payloads["get_governance_summary"]
        if gv.get("status") == "denied":
            parts.append("Governance summaries are restricted to administrators.")
        else:
            ac = gv.get("access", {})
            parts.append(
                f"Governance: {ac.get('users_active')} active users, {ac.get('mfa_enabled_users')} "
                f"with MFA; {gv.get('audit', {}).get('events_total')} audit events recorded. "
                "The N=10 suppression threshold is provisional, pending Privacy Owner approval."
            )

    if "get_historical_context_status" in tool_payloads:
        hc = tool_payloads["get_historical_context_status"]
        events = hc.get("historical_events") or []
        if events:
            ev_lines = []
            for ev in events:
                vp = (
                    f"{ev['total_votes_polled']:,} votes polled"
                    if ev.get("total_votes_polled") is not None
                    else "votes polled unavailable"
                )
                el = (
                    f"{ev['total_electors']:,} electors"
                    if ev.get("total_electors") is not None
                    else "electors unavailable"
                )
                ev_lines.append(f"{ev['election_year']}: {el}, {vp}")
            parts.append(
                f"Constituency-level historical aggregates: {'; '.join(ev_lines)}. "
                f"Booth-level historical status: {hc.get('booth_level_status', 'unavailable').upper()}. "
                f"{hc.get('reason', '')}"
            )
        else:
            parts.append(
                f"Historical context status: {hc.get('status', 'unavailable').upper()}. {hc.get('reason', '')}"
            )

    if "search_approved_documents" in tool_payloads:
        chunks = tool_payloads["search_approved_documents"].get("chunks", [])
        if chunks:
            top = chunks[0]
            parts.append(
                f"From approved documentation ({top['title']} — {top['section']}): {top['excerpt'][:220]}..."
            )

    if not parts:
        parts.append(
            "No matching aggregate metrics or approved document passages were found for the current scope."
        )

    if language == "hi":
        return "समग्र विश्लेषणात्मक सारांश (Python Intelligence Engine): " + " ".join(parts)
    if language == "kok":
        return "समग्र विश्लेषणात्मक सारांश (Python Intelligence Engine): " + " ".join(parts)
    return " ".join(parts)


def _build_tool_trace(
    tool: str,
    raw: dict,
    metrics: list[GappaMetricItem],
    citations: list[GappaCitationItem],
    scope: str,
) -> GappaToolTrace:
    domain, source = TOOL_DOMAINS.get(tool, ("unknown", "python_intelligence"))
    status = "available"
    records: int | None = len(metrics) or len(citations) or None
    note: str | None = None
    if tool == "get_governance_summary" and raw.get("status") == "denied":
        status, note = "denied", "Restricted to administrators."
    elif tool == "get_elector_summary":
        status = "available" if raw.get("status") == "available" else "unavailable"
        records = len(raw.get("snapshots") or [])
    elif tool == "get_historical_context_status":
        events = raw.get("historical_events") or []
        records = len(events)
        status = "partial" if raw.get("booth_level_status") != "available" else "available"
        if not events:
            status = "unavailable"
        note = "Constituency-level aggregates only; booth-level results unavailable."
    elif tool == "get_booth_registry":
        records = int(raw.get("registry_total") or 0)
        status = "available" if records else "unavailable"
    elif tool == "get_constituency_overview":
        records = len(raw.get("items") or [])
        status = "available" if records else "unavailable"
    elif tool == "get_import_quality":
        records = int(raw.get("total_batches") or 0)
        status = "available" if records else "unavailable"
    elif tool == "get_data_source_status":
        records = len(raw.get("datasets") or [])
    elif tool == "search_approved_documents":
        chunks = raw.get("chunks") or []
        records = len(chunks)
        status = "available" if chunks else "unavailable"
        if raw.get("retrieval_mode") != "qdrant_live":
            source = "python_intelligence"
            note = "Local allowlisted document index used; Qdrant was not queried."
    elif metrics and all(m.status != "available" for m in metrics):
        status = "unavailable"
    elif any(m.status != "available" for m in metrics):
        status = "partial"
    return GappaToolTrace(
        tool=tool,
        domain=domain,
        source=source,  # type: ignore[arg-type]
        status=status,  # type: ignore[arg-type]
        scope=scope,
        records_returned=records,
        retrieved_at=datetime.now(UTC),
        note=note,
    )


def _answer_basis(traces: list[GappaToolTrace], provider_mode: str) -> str:
    used_qdrant = any(t.source == "qdrant" and t.status == "available" for t in traces)
    used_sql = any(t.source in ("postgresql", "python_intelligence") for t in traces)
    if used_qdrant and used_sql:
        return "postgresql+qdrant"
    if used_qdrant:
        return "qdrant"
    if used_sql:
        return "postgresql"
    return "model_only"


def run_gappa_chat(
    db: Session,
    *,
    payload: GappaChatRequest,
    authorized_booth_ids: set[UUID],
    authorized_constituency_ids: set[UUID],
    scoped_booth_ids: set[UUID],
    actor_roles: frozenset[str] = frozenset(),
    reasoning_provider: ReasoningProviderPort | None = None,
    translation_provider: TranslationProviderPort | None = None,
    cfg: GappaSettings = gappa_settings,
) -> GappaChatResponse:
    """Execute end-to-end GAPPA orchestration with RBAC, tools, RAG, budget, and safety."""
    now = datetime.now(UTC)

    # 1. Safety & prompt-injection guard
    is_safe, violation = check_message_safety(payload.message)
    if not is_safe:
        return GappaChatResponse(
            answer=_REFUSAL_MESSAGES[payload.language],
            language=payload.language,
            summary=f"Request declined by privacy/safety policy ({violation}).",
            limitations=[f"Blocked policy rule: {violation}"],
            data_status="denied",
            suggested_followups=_FOLLOWUPS[payload.language],
            provider_mode="refused_safety",
            generated_at=now,
        )

    # 2. Run deterministic allowlisted cross-data tools inside user scope
    tool_names = classify_tools(payload.message)
    all_metrics: list[GappaMetricItem] = []
    all_citations: list[GappaCitationItem] = []
    all_limitations: list[str] = []
    tool_payloads: dict[str, dict] = {}

    base_args = {
        "constituency_id": payload.context.constituency_id,
        "booth_id": payload.context.booth_id,
        "survey_version_id": payload.context.survey_version_id,
        "period_start": payload.context.period_start,
        "period_end": payload.context.period_end,
    }
    tool_traces: list[GappaToolTrace] = []
    scope_label = (
        str(payload.context.constituency_id)
        if payload.context.constituency_id
        else "authorised scope"
    )
    for t_name in tool_names:
        t_args = (
            {"query": payload.message, "limit": cfg.gappa_retrieval_limit}
            if t_name == "search_approved_documents"
            else base_args
        )
        m_list, c_list, l_list, raw_data = execute_allowlisted_tool(
            t_name,
            t_args,
            db=db,
            authorized_booth_ids=authorized_booth_ids,
            scoped_booth_ids=scoped_booth_ids,
            actor_roles=actor_roles,
        )
        all_metrics.extend(m_list)
        all_citations.extend(c_list)
        all_limitations.extend(l_list)
        tool_payloads[t_name] = raw_data
        tool_traces.append(_build_tool_trace(t_name, raw_data, m_list, c_list, scope_label))

    # Deduplicate citations by evidence_id
    seen_ev: set[str] = set()
    unique_citations: list[GappaCitationItem] = []
    for c in all_citations:
        if c.evidence_id not in seen_ev:
            seen_ev.add(c.evidence_id)
            unique_citations.append(c)

    # Deduplicate limitations
    unique_limits = list(dict.fromkeys(all_limitations))

    # 3. Validated UI actions (strictly allowlisted & scope-checked)
    ui_actions: list[GappaUiAction] = []
    q_low = payload.message.lower()
    if any(k in q_low for k in ("map", "show booth", "highlight")) and (
        payload.context.booth_id or payload.context.constituency_id
    ):
        target_id = str(payload.context.booth_id or payload.context.constituency_id)
        candidate = GappaUiAction(action="highlight_geographic_unit", entity_id=target_id)
        validated = validate_ui_action(
            candidate,
            authorized_booth_ids=authorized_booth_ids,
            authorized_constituency_ids=authorized_constituency_ids,
        )
        if validated:
            ui_actions.append(validated)
    elif "report" in q_low or "excel" in q_low:
        ui_actions.append(GappaUiAction(action="open_report_preview"))

    # 4. Determine data status honestly
    data_status: DataStatus = "available"
    if all_metrics and all(m.status == "suppressed" for m in all_metrics):
        data_status = "suppressed"
    elif "get_historical_context_status" in tool_payloads and not all_metrics:
        if tool_payloads["get_historical_context_status"].get("status") == "unavailable":
            data_status = "unavailable"
    elif any(m.status == "suppressed" for m in all_metrics):
        data_status = "partial"

    # 5. External reasoning provider with atomic PostgreSQL budget guardrail (if configured)
    provider = reasoning_provider or SarvamTokenFactoryAdapter(cfg)
    translator = translation_provider or SarvamTranslateAdapter(cfg)
    want_devanagari_translate = payload.output_mode == "kok_devanagari" and cfg.has_sarvam_key

    provider_mode: str = "deterministic_tools_only"
    model_used: str | None = None
    soft_alert = False
    answer_text = _build_deterministic_answer(
        language=payload.language,
        metrics=all_metrics,
        citations=unique_citations,
        limitations=unique_limits,
        tool_payloads=tool_payloads,
    )

    if reasoning_provider is not None or cfg.has_sarvam_key:
        max_reserved = glm_cost_inr(cfg.gappa_max_input_tokens, 0, cfg.gappa_max_output_tokens)
        planned_chars = 600 if want_devanagari_translate else 0
        if want_devanagari_translate:
            max_reserved += translate_cost_inr(planned_chars)

        month_key, soft_alert = reserve_budget(
            db,
            provider="sarvam_token_factory",
            model=cfg.gappa_model,
            max_cost_inr=max_reserved,
            planned_translation_chars=planned_chars,
            cfg=cfg,
        )
        evidence_blob = json.dumps(
            {
                "language": payload.language,
                "metrics": [m.model_dump(mode="json") for m in all_metrics[:10]],
                "citations": [c.model_dump(mode="json") for c in unique_citations[:6]],
                "limitations": unique_limits[:3],
                "tool_payloads": tool_payloads,
            },
            default=str,
        )[:9000]
        user_prompt = (
            f"User question (respond in language='{payload.language}'): {payload.message}\n\n"
            f"Trusted Python Intelligence Tool Results (do NOT alter numbers or invent citations):\n"
            f"{evidence_blob}"
        )
        try:
            res = provider.generate(
                system_prompt=GOA_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                max_output_tokens=cfg.gappa_max_output_tokens,
            )
            answer_text = redact_secrets(res.text)
            translated_chars = 0
            if want_devanagari_translate:
                answer_text, translated_chars = translator.translate_to_devanagari_konkani(
                    answer_text
                )
            settle_budget(
                db,
                month=month_key,
                provider="sarvam_token_factory",
                model=res.usage.model,
                reserved_cost_inr=max_reserved,
                input_tokens=res.usage.input_tokens,
                cached_tokens=res.usage.cached_tokens,
                output_tokens=res.usage.output_tokens,
                translated_characters=translated_chars,
            )
            provider_mode = "live_sarvam"
            model_used = res.usage.model
        except (ProviderUnconfiguredError, ProviderRequestError) as exc:
            release_reservation(
                db,
                month=month_key,
                provider="sarvam_token_factory",
                model=cfg.gappa_model,
                reserved_cost_inr=max_reserved,
            )
            unique_limits.append(
                f"External reasoning provider unavailable ({exc}); returning deterministic tool summary."
            )
    else:
        unique_limits.append(
            "External LLM provider is not configured (SARVAM_API_KEY unset); response synthesized deterministically from verified Python Intelligence tools."
        )

    return GappaChatResponse(
        answer=redact_secrets(answer_text),
        language=payload.language,
        summary=f"Executed {len(tool_names)} allowlisted tool(s): {', '.join(tool_names)}.",
        supporting_metrics=all_metrics,
        evidence=unique_citations,
        limitations=unique_limits,
        data_status=data_status,
        suggested_followups=_FOLLOWUPS[payload.language],
        ui_actions=ui_actions,
        tool_trace=tool_traces,
        answer_basis=_answer_basis(tool_traces, provider_mode),
        provider_mode=provider_mode,  # type: ignore[arg-type]
        model_used=model_used,
        soft_budget_alert=soft_alert,
        generated_at=now,
    )
