"""Idempotent CLI command for inspecting/indexing approved non-personal RAG documents."""

import sys

from mapu_api.core.database import SessionLocal
from mapu_api.modules.gappa.retrieval import (
    DEFAULT_KNOWLEDGE_INDEX,
    ingest_allowlist_to_qdrant,
    inspect_qdrant_rag_state,
)


def main() -> None:
    if "--qdrant" in sys.argv:
        db = SessionLocal() if SessionLocal is not None else None
        try:
            result = ingest_allowlist_to_qdrant(db=db)
        finally:
            if db is not None:
                db.close()
        print(f"GAPPA Qdrant ingestion complete: {result}")
        return

    summary = DEFAULT_KNOWLEDGE_INDEX.ingest_allowlist()
    qdrant_state = inspect_qdrant_rag_state()
    print(
        f"GAPPA local allowlist preprocessing complete: processed={summary.processed_docs}, "
        f"skipped_unchanged={summary.skipped_unchanged}, total_chunks={summary.total_chunks}, "
        f"missing={summary.missing_docs} | qdrant_rag_status={qdrant_state.rag_status} "
        f"(reachable={qdrant_state.reachable}, points={qdrant_state.points_count}, "
        f"embedding_provider={qdrant_state.embedding_provider})"
    )


if __name__ == "__main__":
    main()
