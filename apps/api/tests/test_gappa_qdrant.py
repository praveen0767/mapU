from decimal import Decimal

import httpx
import pytest
from sqlalchemy.orm import Session

from mapu_api.modules.gappa.budget import (
    embedding_cost_inr,
    get_monthly_budget_summary,
    record_embedding_usage,
)
from mapu_api.modules.gappa.config import GappaSettings
from mapu_api.modules.gappa.orchestrator import classify_tools
from mapu_api.modules.gappa.provider import (
    EmbeddingResult,
    EmbeddingUsage,
    ProviderRequestError,
    ProviderUnconfiguredError,
    SarvamEmbeddingAdapter,
    format_embedding_input,
    set_last_embedding_request_status,
)
from mapu_api.modules.gappa.retrieval import (
    APPROVED_DOC_ALLOWLIST,
    ingest_allowlist_to_qdrant,
    inspect_qdrant_rag_state,
    search_qdrant_live,
)


def test_embedding_pricing_and_prefixes() -> None:
    assert embedding_cost_inr(1_000_000) == Decimal("2.000000")
    assert embedding_cost_inr(50_000) == Decimal("0.100000")
    assert embedding_cost_inr(0) == Decimal("0.000000")

    assert format_embedding_input("Coverage formula", task="query") == (
        "task: search result | query: Coverage formula"
    )
    assert format_embedding_input("Coverage formula", task="document", title="Metrics") == (
        "title: Metrics | text: Coverage formula"
    )
    tools = classify_tools("What is the methodology for calculating operational coverage?")
    assert "search_approved_documents" in tools
    assert "get_metric_definition" in tools


def test_sarvam_embedding_adapter_contract_validation(monkeypatch) -> None:
    set_last_embedding_request_status(None)

    # 1. Missing SARVAM_API_KEY raises ProviderUnconfiguredError (no OpenAI key required)
    unconfigured = SarvamEmbeddingAdapter(GappaSettings(sarvam_api_key=None, openai_api_key=None))
    with pytest.raises(ProviderUnconfiguredError):
        unconfigured.embed(["hello"])

    cfg = GappaSettings(
        sarvam_api_key="sk-sarvam-unit-test",
        sarvam_base_url="https://api.sarvam.ai/v2",
        sarvam_embedding_model="embeddinggemma-2",
        sarvam_embedding_dimensions=768,
    )
    adapter = SarvamEmbeddingAdapter(cfg)

    # 2. Empty inputs rejected
    with pytest.raises(ValueError, match="non-empty"):
        adapter.embed([])
    with pytest.raises(ValueError, match="non-empty"):
        adapter.embed(["   "])

    # 3. Valid 768-dim out-of-order response is re-ordered & validated with retry on 500
    calls = {"n": 0}

    def _mock_post(url: str, *, headers, json, timeout):
        calls["n"] += 1
        assert url == "https://api.sarvam.ai/v2/embeddings"
        assert json["model"] == "embeddinggemma-2"
        req = httpx.Request("POST", url)
        if calls["n"] == 1:
            return httpx.Response(503, text="transient", request=req)
        return httpx.Response(
            200,
            json={
                "model": "embeddinggemma-2",
                "data": [
                    {"index": 1, "embedding": [0.2] * 768},
                    {"index": 0, "embedding": [0.1] * 768},
                ],
                "usage": {"prompt_tokens": 42, "total_tokens": 42},
            },
            request=req,
        )

    monkeypatch.setattr(httpx, "post", _mock_post)
    res = adapter.embed(["first doc", "second doc"], task="document", titles=["A", "B"])
    assert calls["n"] == 2
    assert res.dimensions == 768
    assert res.usage.input_tokens == 42
    assert res.vectors[0][0] == pytest.approx(0.1)
    assert res.vectors[1][0] == pytest.approx(0.2)

    # 4. Wrong vector dimension (e.g. 512 instead of 768) rejected
    def _bad_dim(url: str, **kwargs):
        req = httpx.Request("POST", url)
        return httpx.Response(
            200,
            json={"data": [{"index": 0, "embedding": [0.1] * 512}], "usage": {"prompt_tokens": 5}},
            request=req,
        )

    monkeypatch.setattr(httpx, "post", _bad_dim)
    with pytest.raises(ProviderRequestError, match="dimension mismatch"):
        adapter.embed(["test"])

    # 5. Non-finite value (NaN) rejected
    def _bad_nan(url: str, **kwargs):
        req = httpx.Request("POST", url)
        raw_vals = ",".join(["0.1"] * 767 + ["NaN"])
        return httpx.Response(
            200,
            text=f'{{"data":[{{"index":0,"embedding":[{raw_vals}]}}],"usage":{{"prompt_tokens":5}}}}',
            headers={"Content-Type": "application/json"},
            request=req,
        )

    monkeypatch.setattr(httpx, "post", _bad_nan)
    with pytest.raises(ProviderRequestError, match="non-finite"):
        adapter.embed(["test"])

    set_last_embedding_request_status(None)


def test_qdrant_rag_status_distinguishes_all_degraded_and_operational_states(monkeypatch) -> None:
    set_last_embedding_request_status(None)

    # 1. Unconfigured
    unconfigured = inspect_qdrant_rag_state(GappaSettings(qdrant_url=None))
    assert unconfigured.configured is False
    assert unconfigured.reachable is False
    assert unconfigured.rag_operational is False
    assert unconfigured.rag_status == "unconfigured"

    # 2. Configured but unreachable
    def _fail_get(*args, **kwargs):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "get", _fail_get)
    unreachable = inspect_qdrant_rag_state(GappaSettings(qdrant_url="http://qdrant:6333"))
    assert unreachable.configured is True
    assert unreachable.reachable is False
    assert unreachable.rag_operational is False
    assert unreachable.rag_status == "unreachable"

    # 3. Reachable Qdrant, collection missing, no embedding key -> degraded_no_embeddings
    def _reachable_empty(url: str, *args, **kwargs):
        req = httpx.Request("GET", url)
        if url.endswith("/readyz"):
            return httpx.Response(200, text="all shards are ready", request=req)
        return httpx.Response(404, json={"status": {"error": "Not found"}}, request=req)

    monkeypatch.setattr(httpx, "get", _reachable_empty)
    no_emb = inspect_qdrant_rag_state(
        GappaSettings(qdrant_url="http://qdrant:6333", openai_api_key=None, sarvam_api_key=None)
    )
    assert no_emb.reachable is True
    assert no_emb.collection_exists is False
    assert no_emb.points_count == 0
    assert no_emb.rag_operational is False
    assert no_emb.rag_status == "degraded_no_embeddings"

    # 4. Reachable Qdrant + SARVAM_API_KEY configured (no OpenAI key), unindexed -> degraded_unindexed
    unindexed = inspect_qdrant_rag_state(
        GappaSettings(
            qdrant_url="http://qdrant:6333",
            sarvam_api_key="sk-sarvam-synthetic",
            openai_api_key=None,
        )
    )
    assert unindexed.reachable is True
    assert unindexed.embedding_provider == "sarvam"
    assert unindexed.collection_exists is False
    assert unindexed.rag_operational is False
    assert unindexed.rag_status == "degraded_unindexed"

    # 5. Reachable Qdrant + 768-dim populated collection + SARVAM_API_KEY -> operational
    def _reachable_indexed(url: str, *args, **kwargs):
        req = httpx.Request("GET", url)
        if url.endswith("/readyz"):
            return httpx.Response(200, text="all shards are ready", request=req)
        return httpx.Response(
            200,
            json={
                "result": {
                    "points_count": 44,
                    "config": {"params": {"vectors": {"size": 768, "distance": "Cosine"}}},
                }
            },
            request=req,
        )

    monkeypatch.setattr(httpx, "get", _reachable_indexed)
    set_last_embedding_request_status(True)
    op = inspect_qdrant_rag_state(
        GappaSettings(
            qdrant_url="http://qdrant:6333",
            sarvam_api_key="sk-sarvam-synthetic",
            openai_api_key=None,
        )
    )
    assert op.reachable is True
    assert op.collection_exists is True
    assert op.points_count == 44
    assert op.vector_size == 768
    assert op.distance == "Cosine"
    assert op.embedding_request_successful is True
    assert op.rag_operational is True
    assert op.rag_status == "operational"

    # 6. Populated collection with failed embedding request -> degraded_embedding_failed
    set_last_embedding_request_status(False)
    failed_emb = inspect_qdrant_rag_state(
        GappaSettings(qdrant_url="http://qdrant:6333", sarvam_api_key="sk-sarvam-synthetic")
    )
    assert failed_emb.rag_operational is False
    assert failed_emb.rag_status == "degraded_embedding_failed"

    # 7. Populated collection WITHOUT embedding key must NOT report operational
    set_last_embedding_request_status(None)
    pop_no_emb = inspect_qdrant_rag_state(
        GappaSettings(qdrant_url="http://qdrant:6333", openai_api_key=None, sarvam_api_key=None)
    )
    assert pop_no_emb.points_count == 44
    assert pop_no_emb.rag_operational is False
    assert pop_no_emb.rag_status == "degraded_no_embeddings"


def test_qdrant_ingestion_refuses_fabricated_vectors_and_validates_search_allowlist(
    monkeypatch,
) -> None:
    cfg = GappaSettings(
        qdrant_url="http://qdrant:6333",
        openai_api_key=None,
        sarvam_api_key=None,
    )
    with pytest.raises(ProviderUnconfiguredError, match="refusing to insert fabricated vectors"):
        ingest_allowlist_to_qdrant(cfg=cfg)

    # Verify search_qdrant_live filters out any non-allowlisted source_path
    class _StubEmbedder:
        def embed(self, texts, *, task="document", titles=None):
            assert task == "query"
            return EmbeddingResult(
                vectors=[[0.01] * 768],
                dimensions=768,
                usage=EmbeddingUsage(input_tokens=12, model="embeddinggemma-2"),
            )

    def _mock_search_post(url: str, **kwargs):
        req = httpx.Request("POST", url)
        return httpx.Response(
            200,
            json={
                "result": [
                    {
                        "id": "pt-1",
                        "score": 0.91,
                        "payload": {
                            "doc_id": "abc",
                            "chunk_id": "abc:1",
                            "title": "Phase 4A Intelligence Engine Foundation",
                            "source_path": APPROVED_DOC_ALLOWLIST[3],
                            "section": "Operational Coverage",
                            "content": "Operational coverage equals active booths / total booths.",
                            "checksum": "sha256test",
                            "doc_category": "intelligence_metrics",
                            "language": "en",
                            "publication_date": "2026-12-20",
                        },
                    },
                    {
                        "id": "pt-blocked",
                        "score": 0.99,
                        "payload": {
                            "doc_id": "bad",
                            "chunk_id": "bad:1",
                            "title": "Restricted Secrets",
                            "source_path": ".env.deploy",
                            "section": "Secrets",
                            "content": "SHOULD NEVER BE RETURNED",
                            "checksum": "x",
                        },
                    },
                ]
            },
            request=req,
        )

    monkeypatch.setattr(httpx, "post", _mock_search_post)
    chunks, usage = search_qdrant_live(
        "What is the methodology for calculating operational coverage?",
        embedding_provider=_StubEmbedder(),
        cfg=GappaSettings(qdrant_url="http://qdrant:6333", sarvam_api_key="sk-test"),
    )
    assert usage.input_tokens == 12
    assert len(chunks) == 1
    assert chunks[0].source_path == APPROVED_DOC_ALLOWLIST[3]
    assert chunks[0].chunk_id == "abc:1"
    assert chunks[0].score == pytest.approx(0.91)


@pytest.mark.integration
def test_embedding_usage_recorded_in_postgres_budget_ledger(db_session: Session) -> None:
    cfg = GappaSettings(gappa_monthly_limit_inr=Decimal("420.00"))
    before = get_monthly_budget_summary(db_session, cfg=cfg).estimated_cost_inr
    row = record_embedding_usage(
        db_session,
        input_tokens=500_000,
        provider="sarvam_token_factory",
        model="embeddinggemma-2",
        cfg=cfg,
    )
    assert row.input_tokens >= 500_000
    after = get_monthly_budget_summary(db_session, cfg=cfg).estimated_cost_inr
    # 500,000 tokens @ INR 2.00 / 1M = INR 1.000000
    assert (after - before) == Decimal("1.000000")
