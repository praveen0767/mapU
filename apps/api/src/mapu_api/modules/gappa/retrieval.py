"""Allowlisted non-personal document ingestion and Qdrant RAG retrieval for GAPPA."""

import hashlib
import re
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import httpx
from sqlalchemy.orm import Session

from mapu_api.core.metrics import ops_metrics
from mapu_api.modules.gappa.budget import record_embedding_usage
from mapu_api.modules.gappa.config import GappaSettings, gappa_settings
from mapu_api.modules.gappa.provider import (
    EmbeddingProviderPort,
    EmbeddingUsage,
    ProviderRequestError,
    ProviderUnconfiguredError,
    SarvamEmbeddingAdapter,
    get_last_embedding_request_status,
)

# Explicit allowlist of approved non-personal product, methodology, and provenance docs.
# Never indexes .env files, credentials, raw survey responses, or voter records.
APPROVED_DOC_ALLOWLIST: tuple[str, ...] = (
    "docs/product/phase-1/09-analytics-reporting-design.md",
    "docs/product/phase-1/25-intelligence-engine-architecture.md",
    "docs/product/phase-3/mandrem-booth-registry-report.md",
    "docs/product/phase-4/04a-intelligence-engine-foundation.md",
    "docs/product/phase-4/04b-intelligence-dashboard.md",
    "docs/product/phase-4/04c-reporting-and-excel-exports.md",
)

_DOC_CATEGORIES: dict[str, str] = {
    "docs/product/phase-1/09-analytics-reporting-design.md": "reporting_methodology",
    "docs/product/phase-1/25-intelligence-engine-architecture.md": "system_architecture",
    "docs/product/phase-3/mandrem-booth-registry-report.md": "verified_source_provenance",
    "docs/product/phase-4/04a-intelligence-engine-foundation.md": "intelligence_metrics",
    "docs/product/phase-4/04b-intelligence-dashboard.md": "dashboard_specification",
    "docs/product/phase-4/04c-reporting-and-excel-exports.md": "reporting_and_exports",
}

RagStatus = Literal[
    "operational",
    "degraded_unindexed",
    "degraded_no_embeddings",
    "degraded_embedding_failed",
    "unconfigured",
    "unreachable",
]


@dataclass(frozen=True)
class QdrantRagStatus:
    configured: bool
    reachable: bool
    collection_name: str
    collection_exists: bool
    points_count: int
    vector_size: int | None
    distance: str | None
    embedding_provider_configured: bool
    embedding_provider: str
    embedding_model: str
    embedding_request_successful: bool | None
    rag_operational: bool
    rag_status: RagStatus


@dataclass(frozen=True)
class ApprovedDocChunk:
    doc_id: str
    chunk_id: str
    title: str
    source_path: str
    section: str
    content: str
    checksum: str
    doc_category: str = "approved_documentation"
    language: str = "en"
    publication_date: str | None = None
    score: float | None = None


@dataclass
class IngestionSummary:
    processed_docs: int = 0
    skipped_unchanged: int = 0
    total_chunks: int = 0
    missing_docs: list[str] | None = None


def _repo_root() -> Path:
    resolved = Path(__file__).resolve()
    for parent in resolved.parents:
        if (parent / "docs" / "product").is_dir():
            return parent
    return resolved.parents[-1]


def _extract_publication_date(text: str) -> str | None:
    match = re.search(r"\*\*(?:Date|Updated):\*\*\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", text)
    return match.group(1) if match else None


def chunk_markdown(
    *,
    source_path: str,
    text: str,
    checksum: str,
    max_chars: int = 900,
) -> list[ApprovedDocChunk]:
    """Deterministic heading-aware markdown chunker preserving tables and definitions."""
    lines = text.splitlines()
    title = Path(source_path).stem
    for line in lines:
        if line.startswith("# "):
            title = line[2:].strip()
            break

    pub_date = _extract_publication_date(text)
    category = _DOC_CATEGORIES.get(source_path, "approved_documentation")

    sections: list[tuple[str, list[str]]] = []
    current_heading = "Overview"
    current_lines: list[str] = []
    for line in lines:
        if line.startswith(("## ", "### ")):
            if current_lines:
                sections.append((current_heading, current_lines))
            current_heading = line.lstrip("#").strip()
            current_lines = []
        else:
            current_lines.append(line)
    if current_lines:
        sections.append((current_heading, current_lines))

    doc_id = hashlib.sha256(source_path.encode("utf-8")).hexdigest()[:16]
    chunks: list[ApprovedDocChunk] = []
    chunk_idx = 0
    for heading, sec_lines in sections:
        body = "\n".join(sec_lines).strip()
        if not body:
            continue
        start = 0
        while start < len(body):
            part = body[start : start + max_chars].strip()
            if part:
                chunk_idx += 1
                chunks.append(
                    ApprovedDocChunk(
                        doc_id=doc_id,
                        chunk_id=f"{doc_id}:{chunk_idx}",
                        title=title,
                        source_path=source_path,
                        section=heading,
                        content=part,
                        checksum=checksum,
                        doc_category=category,
                        language="en",
                        publication_date=pub_date,
                    )
                )
            start += max_chars
    return chunks


class ApprovedKnowledgeIndex:
    """In-process checksum-cached allowlist index with Qdrant vector retrieval adapter."""

    def __init__(self, repo_root: Path | None = None) -> None:
        self._root = repo_root or _repo_root()
        self._checksums: dict[str, str] = {}
        self._chunks_by_path: dict[str, list[ApprovedDocChunk]] = {}

    def ingest_allowlist(
        self, allowlist: tuple[str, ...] = APPROVED_DOC_ALLOWLIST
    ) -> IngestionSummary:
        processed = 0
        skipped = 0
        missing: list[str] = []

        for rel_path in allowlist:
            norm = rel_path.replace("\\", "/")
            if ".env" in norm or "restricted" in norm or "secret" in norm:
                raise ValueError(f"Prohibited document path rejected: {rel_path}")
            full_path = self._root / rel_path
            if not full_path.is_file():
                missing.append(rel_path)
                continue
            raw = full_path.read_text(encoding="utf-8")
            checksum = hashlib.sha256(raw.encode("utf-8")).hexdigest()
            if self._checksums.get(norm) == checksum:
                skipped += 1
                continue
            self._chunks_by_path[norm] = chunk_markdown(
                source_path=norm, text=raw, checksum=checksum
            )
            self._checksums[norm] = checksum
            processed += 1

        total_chunks = sum(len(c) for c in self._chunks_by_path.values())
        return IngestionSummary(
            processed_docs=processed,
            skipped_unchanged=skipped,
            total_chunks=total_chunks,
            missing_docs=missing,
        )

    def all_chunks(self) -> list[ApprovedDocChunk]:
        if not self._chunks_by_path:
            self.ingest_allowlist()
        return [c for chunks in self._chunks_by_path.values() for c in chunks]

    def chunks_by_source(self) -> dict[str, list[ApprovedDocChunk]]:
        if not self._chunks_by_path:
            self.ingest_allowlist()
        return dict(self._chunks_by_path)

    def search_local(self, query: str, *, limit: int = 4) -> list[ApprovedDocChunk]:
        chunks = self.all_chunks()
        tokens = [t for t in re.findall(r"[a-z0-9_]+", query.lower()) if len(t) >= 2]
        if not tokens:
            return []

        scored: list[tuple[int, str, ApprovedDocChunk]] = []
        for chunk in chunks:
            haystack = f"{chunk.title} {chunk.section} {chunk.content}".lower()
            score = sum(haystack.count(tok) for tok in set(tokens))
            if score > 0:
                scored.append((score, chunk.chunk_id, chunk))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [item[2] for item in scored[:limit]]

    def search_qdrant_if_configured(
        self,
        query_vector: list[float],
        *,
        limit: int = 4,
        score_threshold: float | None = 0.15,
        cfg: GappaSettings = gappa_settings,
    ) -> list[ApprovedDocChunk]:
        if not cfg.qdrant_url:
            return []
        headers = {"Content-Type": "application/json"}
        if cfg.qdrant_api_key:
            headers["api-key"] = cfg.qdrant_api_key
        body: dict[str, object] = {
            "vector": query_vector,
            "limit": limit,
            "with_payload": True,
        }
        if score_threshold is not None:
            body["score_threshold"] = score_threshold
        resp = httpx.post(
            f"{cfg.qdrant_url.rstrip('/')}/collections/{cfg.qdrant_collection}/points/search",
            headers=headers,
            json=body,
            timeout=5.0,
        )
        resp.raise_for_status()
        allowed_set = set(APPROVED_DOC_ALLOWLIST)
        results: list[ApprovedDocChunk] = []
        for pt in resp.json().get("result", []):
            p = pt.get("payload") or {}
            src_path = str(p.get("source_path", ""))
            # Restrict retrieval strictly to approved non-personal allowlist sources
            if src_path not in allowed_set:
                continue
            results.append(
                ApprovedDocChunk(
                    doc_id=str(p.get("doc_id", "")),
                    chunk_id=str(p.get("chunk_id", pt.get("id", ""))),
                    title=str(p.get("title", "Approved Document")),
                    source_path=src_path,
                    section=str(p.get("section", "Overview")),
                    content=str(p.get("content", "")),
                    checksum=str(p.get("checksum", "")),
                    doc_category=str(p.get("doc_category", "approved_documentation")),
                    language=str(p.get("language", "en")),
                    publication_date=p.get("publication_date"),
                    score=float(pt["score"]) if "score" in pt else None,
                )
            )
        return results


DEFAULT_KNOWLEDGE_INDEX = ApprovedKnowledgeIndex()


def inspect_qdrant_rag_state(cfg: GappaSettings = gappa_settings) -> QdrantRagStatus:
    """Inspect real Qdrant reachability, collection existence, and vector counts.

    Never fabricates collection readiness or reports RAG as operational when
    Qdrant is unindexed or embedding credentials are absent/failing.
    """
    base_url = (cfg.qdrant_url or "").strip().rstrip("/")
    collection = cfg.qdrant_collection
    emb_configured = cfg.has_embedding_key
    emb_provider = cfg.active_embedding_provider
    emb_model = cfg.active_embedding_model
    emb_req_ok = get_last_embedding_request_status()

    if not base_url:
        return QdrantRagStatus(
            configured=False,
            reachable=False,
            collection_name=collection,
            collection_exists=False,
            points_count=0,
            vector_size=None,
            distance=None,
            embedding_provider_configured=emb_configured,
            embedding_provider=emb_provider,
            embedding_model=emb_model,
            embedding_request_successful=emb_req_ok,
            rag_operational=False,
            rag_status="unconfigured",
        )

    headers: dict[str, str] = {}
    if cfg.qdrant_api_key:
        headers["api-key"] = cfg.qdrant_api_key

    try:
        ready = httpx.get(f"{base_url}/readyz", headers=headers, timeout=2.0)
        if not (200 <= ready.status_code < 300):
            return QdrantRagStatus(
                configured=True,
                reachable=False,
                collection_name=collection,
                collection_exists=False,
                points_count=0,
                vector_size=None,
                distance=None,
                embedding_provider_configured=emb_configured,
                embedding_provider=emb_provider,
                embedding_model=emb_model,
                embedding_request_successful=emb_req_ok,
                rag_operational=False,
                rag_status="unreachable",
            )
    except httpx.HTTPError:
        return QdrantRagStatus(
            configured=True,
            reachable=False,
            collection_name=collection,
            collection_exists=False,
            points_count=0,
            vector_size=None,
            distance=None,
            embedding_provider_configured=emb_configured,
            embedding_provider=emb_provider,
            embedding_model=emb_model,
            embedding_request_successful=emb_req_ok,
            rag_operational=False,
            rag_status="unreachable",
        )

    collection_exists = False
    points_count = 0
    vector_size: int | None = None
    distance: str | None = None
    try:
        col_resp = httpx.get(
            f"{base_url}/collections/{collection}",
            headers=headers,
            timeout=2.0,
        )
        if col_resp.status_code == 200:
            collection_exists = True
            res = col_resp.json().get("result") or {}
            points_count = int(res.get("points_count") or 0)
            vectors_cfg = ((res.get("config") or {}).get("params") or {}).get("vectors") or {}
            if isinstance(vectors_cfg, dict) and "size" in vectors_cfg:
                vector_size = int(vectors_cfg["size"])
                distance = str(vectors_cfg.get("distance", ""))
    except httpx.HTTPError:
        pass

    if not emb_configured:
        rag_status: RagStatus = "degraded_no_embeddings"
        rag_operational = False
    elif emb_req_ok is False:
        rag_status = "degraded_embedding_failed"
        rag_operational = False
    elif not collection_exists or points_count == 0:
        rag_status = "degraded_unindexed"
        rag_operational = False
    else:
        rag_status = "operational"
        rag_operational = True

    return QdrantRagStatus(
        configured=True,
        reachable=True,
        collection_name=collection,
        collection_exists=collection_exists,
        points_count=points_count,
        vector_size=vector_size,
        distance=distance,
        embedding_provider_configured=emb_configured,
        embedding_provider=emb_provider,
        embedding_model=emb_model,
        embedding_request_successful=emb_req_ok,
        rag_operational=rag_operational,
        rag_status=rag_status,
    )


def _qdrant_headers(cfg: GappaSettings) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if cfg.qdrant_api_key:
        headers["api-key"] = cfg.qdrant_api_key
    return headers


def _existing_source_checksums(
    base_url: str, collection: str, headers: dict[str, str]
) -> dict[str, set[str]]:
    """Fetch existing (source_path -> {checksums}) currently stored in Qdrant."""
    existing: dict[str, set[str]] = {}
    offset = None
    while True:
        payload: dict[str, object] = {
            "limit": 256,
            "with_payload": ["source_path", "checksum"],
            "with_vector": False,
        }
        if offset is not None:
            payload["offset"] = offset
        resp = httpx.post(
            f"{base_url}/collections/{collection}/points/scroll",
            headers=headers,
            json=payload,
            timeout=10.0,
        )
        resp.raise_for_status()
        res = resp.json().get("result") or {}
        for pt in res.get("points") or []:
            pl = pt.get("payload") or {}
            sp = pl.get("source_path")
            cs = pl.get("checksum")
            if sp and cs:
                existing.setdefault(str(sp), set()).add(str(cs))
        offset = res.get("next_page_offset")
        if offset is None:
            break
    return existing


def ingest_allowlist_to_qdrant(
    index: ApprovedKnowledgeIndex = DEFAULT_KNOWLEDGE_INDEX,
    *,
    db: Session | None = None,
    embedding_provider: EmbeddingProviderPort | None = None,
    cfg: GappaSettings = gappa_settings,
) -> dict[str, object]:
    """Idempotently embed with Sarvam EmbeddingGemma 2 (768-dim) and upsert into Qdrant."""
    if not cfg.qdrant_url:
        raise RuntimeError("QDRANT_URL is not configured.")
    provider = embedding_provider or SarvamEmbeddingAdapter(cfg)
    if embedding_provider is None and not cfg.has_sarvam_key:
        raise ProviderUnconfiguredError(
            "SARVAM_API_KEY is not configured; refusing to insert fabricated vectors into Qdrant."
        )

    summary = index.ingest_allowlist()
    by_source = index.chunks_by_source()
    if not by_source:
        raise RuntimeError("No approved allowlisted documents found to ingest.")

    base_url = cfg.qdrant_url.rstrip("/")
    headers = _qdrant_headers(cfg)
    col_url = f"{base_url}/collections/{cfg.qdrant_collection}"
    expected_dim = cfg.sarvam_embedding_dimensions

    # Inspect existing collection before creating — never silently delete/recreate
    check = httpx.get(col_url, headers=headers, timeout=5.0)
    if check.status_code == 404:
        create_resp = httpx.put(
            col_url,
            headers=headers,
            json={"vectors": {"size": expected_dim, "distance": "Cosine"}},
            timeout=10.0,
        )
        create_resp.raise_for_status()
        existing_checksums: dict[str, set[str]] = {}
    else:
        check.raise_for_status()
        res = check.json().get("result") or {}
        vcfg = ((res.get("config") or {}).get("params") or {}).get("vectors") or {}
        cur_size = int(vcfg.get("size", 0)) if isinstance(vcfg, dict) else 0
        cur_dist = str(vcfg.get("distance", "")) if isinstance(vcfg, dict) else ""
        if cur_size != expected_dim or cur_dist.lower() != "cosine":
            raise RuntimeError(
                f"Existing collection '{cfg.qdrant_collection}' has incompatible config "
                f"(size={cur_size}, distance={cur_dist}); expected size={expected_dim}, distance=Cosine."
            )
        existing_checksums = _existing_source_checksums(base_url, cfg.qdrant_collection, headers)

    skipped_docs = 0
    indexed_docs = 0
    upserted_points = 0
    total_input_tokens = 0
    model_used = cfg.sarvam_embedding_model

    for source_path, doc_chunks in by_source.items():
        doc_checksum = doc_chunks[0].checksum
        if existing_checksums.get(source_path) == {doc_checksum}:
            skipped_docs += 1
            continue

        # Remove stale chunks for this source_path if previously indexed with older checksum
        if source_path in existing_checksums:
            del_resp = httpx.post(
                f"{col_url}/points/delete?wait=true",
                headers=headers,
                json={
                    "filter": {"must": [{"key": "source_path", "match": {"value": source_path}}]}
                },
                timeout=15.0,
            )
            del_resp.raise_for_status()

        emb_res = provider.embed(
            [c.content for c in doc_chunks],
            task="document",
            titles=[f"{c.title} - {c.section}" for c in doc_chunks],
        )
        total_input_tokens += emb_res.usage.input_tokens
        model_used = emb_res.usage.model

        points = [
            {
                "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"mapu:{c.chunk_id}")),
                "vector": vec,
                "payload": {
                    "doc_id": c.doc_id,
                    "chunk_id": c.chunk_id,
                    "title": c.title,
                    "source_path": c.source_path,
                    "section": c.section,
                    "content": c.content,
                    "checksum": c.checksum,
                    "doc_category": c.doc_category,
                    "language": c.language,
                    "publication_date": c.publication_date,
                },
            }
            for c, vec in zip(doc_chunks, emb_res.vectors, strict=True)
        ]
        upsert = httpx.put(
            f"{col_url}/points?wait=true",
            headers=headers,
            json={"points": points},
            timeout=30.0,
        )
        upsert.raise_for_status()
        indexed_docs += 1
        upserted_points += len(points)

    if db is not None and total_input_tokens > 0:
        record_embedding_usage(
            db,
            input_tokens=total_input_tokens,
            provider="sarvam_token_factory",
            model=model_used,
            cfg=cfg,
        )
        db.commit()

    state = inspect_qdrant_rag_state(cfg)
    return {
        "approved_docs_found": len(by_source),
        "indexed_docs": indexed_docs,
        "skipped_unchanged_docs": skipped_docs,
        "missing_docs": summary.missing_docs or [],
        "upserted_points": upserted_points,
        "qdrant_points_count": state.points_count,
        "collection": cfg.qdrant_collection,
        "vector_size": expected_dim,
        "distance": "Cosine",
        "embedding_model": model_used,
        "embedding_input_tokens": total_input_tokens,
    }


def search_qdrant_live(
    query: str,
    *,
    db: Session | None = None,
    limit: int = 4,
    score_threshold: float | None = 0.15,
    embedding_provider: EmbeddingProviderPort | None = None,
    index: ApprovedKnowledgeIndex = DEFAULT_KNOWLEDGE_INDEX,
    cfg: GappaSettings = gappa_settings,
) -> tuple[list[ApprovedDocChunk], EmbeddingUsage]:
    """Generate a live query embedding via Sarvam EmbeddingGemma 2 and search Qdrant."""
    if not cfg.qdrant_url:
        raise RuntimeError("QDRANT_URL is not configured.")
    provider = embedding_provider or SarvamEmbeddingAdapter(cfg)
    started = time.perf_counter()
    try:
        emb_res = provider.embed([query], task="query")
        if db is not None and emb_res.usage.input_tokens > 0:
            record_embedding_usage(
                db,
                input_tokens=emb_res.usage.input_tokens,
                provider="sarvam_token_factory",
                model=emb_res.usage.model,
                cfg=cfg,
            )
        chunks = index.search_qdrant_if_configured(
            emb_res.vectors[0],
            limit=limit,
            score_threshold=score_threshold,
            cfg=cfg,
        )
        ops_metrics.record_rag(round((time.perf_counter() - started) * 1000, 2), is_error=False)
        return chunks, emb_res.usage
    except (ProviderUnconfiguredError, ProviderRequestError, httpx.HTTPError):
        ops_metrics.record_rag(round((time.perf_counter() - started) * 1000, 2), is_error=True)
        raise
