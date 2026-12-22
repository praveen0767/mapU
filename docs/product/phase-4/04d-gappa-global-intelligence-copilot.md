# Phase 4D — GAPPA Cross-Data Intelligence Copilot & Global Multilingual Foundation

**Date:** 2026-12-20  
**Scope:** Local development, synthetic data only. Integrated vertical slice covering global i18n (`en`, `kok`, `hi`), persistent GAPPA drawer, allowlisted cross-data Python Intelligence tools, allowlisted RAG retrieval, Sarvam Token Factory + Sarvam Translate provider adapters, and atomic PostgreSQL monthly budget ledger (`ai_monthly_usage`).

## 1. Backend Architecture (`apps/api/src/mapu_api/modules/gappa/`)

- `config.py` + `apps/api/.env.gappa.example` (tracked template; actual `.env.gappa` Git-ignored and confirmed via `git check-ignore`).
- `models.py` + Alembic revision `74b6831da0ed` (`ai_monthly_usage` table): atomic PostgreSQL monthly ledger (`SELECT ... FOR UPDATE`), `₹350` pre-tax soft alert, `₹420` pre-tax hard limit, `75,000` monthly Devanagari Konkani translation character quota.
- `budget.py`: `glm_cost_inr` (`₹13.50/M` input, `₹2.50/M` cached, `₹45/M` output) & `translate_cost_inr` (`₹2/1,000` chars), `reserve_budget`, `settle_budget`, `release_reservation`.
- `provider.py`: `SarvamTokenFactoryAdapter` (`https://api.sarvam.ai/v2`, `glm5.3-flash`) and `SarvamTranslateAdapter` (`kok-IN`, `sarvam-translate:v1`, <=2,000 chars). When `SARVAM_API_KEY` is unset, GAPPA never fabricates LLM responses — it runs transparently in `deterministic_tools_only` mode backed by verified Phase 4A Python Intelligence tools and allowlisted document retrieval.
- `retrieval.py` & `ingestion.py`: explicit non-personal allowlist (6 approved methodology/architecture docs), SHA-256 checksum deduplication, Qdrant HTTP search adapter (`QDRANT_URL` optional) with local allowlisted fallback, and hard rejection of `.env`/secret paths.
- `tools.py`: 9 allowlisted, Pydantic-validated tools (`get_operational_overview`, `get_booth_coverage`, `get_assignment_progress`, `get_survey_completion`, `get_community_issue_aggregates`, `compare_operational_metrics`, `get_metric_definition`, `get_historical_context_status`, `search_approved_documents`) calling existing Phase 4A services — **zero arbitrary SQL**.
- `safety.py`: blocks voter profiling, electoral-roll lookups, family trees, raw survey answers, SQL injection, and prompt-injection attempts; validates allowlisted UI actions against user geographic scope; redacts secret patterns.
- `router.py`: `GET /api/v1/gappa/status`, `GET /api/v1/gappa/budget`, `POST /api/v1/gappa/chat` (CSRF + RBAC + scope + metadata-only audit), `POST /api/v1/gappa/feedback`.

## 2. Global Multilingual Infrastructure (`frontend/src/i18n/`)

- Single shared `LocaleProvider` + `useLocale` + `formatters.ts` across the entire application.
- Languages: **English (`en`)**, **Konkani Devanagari (`kok` — कोंकणी)**, **Hindi (`hi` — हिन्दी)** with `Inter` + `Noto Sans Devanagari` font support and `localStorage` persistence (`mapu_locale`).
- Persistent global language selector in `Layout.tsx` and `LoginPage.tsx` preserving route, filters, and active GAPPA conversation.
- Automated coverage validator (`frontend/scripts/validate-i18n.mjs`): **100% key parity** across `en`, `kok`, and `hi` with zero missing or empty keys. *(Konkani translations are human-reviewable fixtures; no professional translation certification is claimed.)*

## 3. Persistent GAPPA UI (`frontend/src/components/gappa/`)

- `GappaContext.tsx` & `GappaDrawer.tsx` wired into `App.tsx` and `Layout.tsx` (available to `ADMIN` and `RESEARCHER` across all authenticated screens without replacing existing pages).
- Supports Escape-to-close, visible scope context bar, contextual suggested questions, Copy, Retry, Clear, Feedback, supporting metrics badges, source citations, limitations, and validated UI actions.

## 4. Remaining External Dependencies & Blockers

- **Live Sarvam / OpenAI Provider Keys (`SARVAM_API_KEY`, `OPENAI_API_KEY`):** Not configured in local `.env.deploy`/`.env.gappa`; live LLM reasoning, translation, and live embedding vectorization are **BLOCKED** pending credentials (mocked provider + live deterministic tool execution tests **PASS**).
- **Browser Acceptance:** Chrome DevTools MCP remains unavailable on host (`DevToolsActivePort` ENOENT).
- **Privacy & Legal Approvals:** Provisional `N=10` threshold and production use remain pending Privacy Owner and Qualified Indian Counsel sign-offs.

## 5. Qdrant Deployment & Live RAG Acceptance (2026-12-20)

| Item | Status | Direct Evidence |
|---|---|---|
| Qdrant Service & Pinned Image | **PASS** | `qdrant/qdrant:v1.13.1` (`mapu-qdrant-deploy`, `compose.deploy.yaml` `profiles: ["qdrant"]`, `restart: unless-stopped`). |
| Network Isolation & Ports | **PASS** | Internal bridge `mapu_internal` only; `Ports={}` (zero host exposure on 6333/6334/6335). |
| Persistent Storage Volume | **PASS** | Dedicated named volume `mapu_qdrant_storage` mounted at `/qdrant/storage`; verified intact after `docker restart mapu-qdrant-deploy`; `mapu_mapu_postgres_dev` (`49` booths) untouched. |
| Internal API Connectivity | **PASS** | `mapu-api-deploy` configured with `QDRANT_URL=http://qdrant:6333`; direct `/readyz` returned `200 all shards are ready`; `/collections` returned `200 {"collections":[]}`. |
| Prior Ingestion Audit | **PASS (Audit Finding)** | Confirmed prior "6 docs / 31 chunks" were in-process Python memory chunks (`ApprovedKnowledgeIndex`), **not** persisted Qdrant vectors. Local preprocessing currently yields `6` allowlisted non-personal docs → `44` deterministic chunks (`0` missing). |
| Qdrant Collection & Indexed Vectors | **BLOCKED** | Target collection `mapu_approved_docs` (`Cosine`, `768` dims for Sarvam `embeddinggemma-2` via `https://api.sarvam.ai/v2/embeddings`): `collection_exists=false`, `indexed_documents=0`, `actual_vectors=0`. `SarvamEmbeddingAdapter` enforces non-empty input, exact `768`-dim finite vectors, strict index ordering, retrieval task prefixes, bounded retry, and `₹2.00 / 1M` input token ledger accounting (`budget.py`), and refuses to insert fabricated vectors without a configured `SARVAM_API_KEY`. |
| Live Vector Retrieval & Citations | **BLOCKED** | `search_qdrant_live()` and GAPPA `search_approved_documents` live-Qdrant routing are implemented and unit-tested (`test_gappa_qdrant.py`), including allowlist permission filtering and citation resolution (`doc:{chunk_id}`). Live execution against `mapu_approved_docs` and live GLM 5.3 Flash response for *"What is the methodology for calculating operational coverage?"* remain **BLOCKED** until `SARVAM_API_KEY` is configured in Git-ignored `.env.deploy`. |
| GAPPA & `/api/ready` Status Integration | **PASS** | `/api/ready` and `/api/v1/gappa/status` independently report Qdrant reachability, collection existence, vector count, embedding provider configuration (`sarvam` / `embeddinggemma-2`), last embedding request outcome (`embedding_request_successful`), `rag_operational`, and LLM configuration (`llm_provider_configured`). |
| Production Qdrant Security Note | **NOT STARTED** | Local internal-only HTTP (`http://qdrant:6333`) is synthetic-dev only; staging/production requires Qdrant Cloud or TLS-protected authenticated Qdrant. |

---

## Live Sarvam + Qdrant RAG + Nginx Gateway Acceptance (`2026-12-21`)

Executed against the live Docker deployment stack (`http://127.0.0.1:8088` → Nginx → Next.js 15 / FastAPI → PostgreSQL 17 + Qdrant `v1.13.1`, zero mocks, zero credential printing):

- **Secret Isolation:** `SARVAM_API_KEY` verified present via boolean check exclusively inside `mapu-api-deploy` (`False` in `postgres`, `qdrant`, `frontend`, `web`; `.env.deploy` Git-ignored and untracked).
- **Live `embeddinggemma-2` (`https://api.sarvam.ai/v2/embeddings`):** HTTP 200, exact `768`-dimensional finite vectors (`L2 norm=1.0`).
- **Persistent Qdrant Indexing (`mapu_approved_docs`):** `6` approved docs, `44` chunks indexed (`status=green`, `points_count=44`, `size=768`, `distance=Cosine`, `10,547` input tokens). Repeat ingestion skipped all `6` unchanged docs (`upserted_points=0`, `points_count=44`, `0` tokens).
- **Live English GAPPA Query through `http://127.0.0.1:8088/api/v1/gappa/chat`:**
  - Prompt: `"Explain the methodology for calculating operational coverage."` (Mandrem `AC-01-MANDREM` constituency context, `48` verified booths).
  - Result: `provider_mode="live_sarvam"`, `model_used="glm5.3-flash"`, executed `3` allowlisted tools (`get_operational_overview`, `search_approved_documents`, `get_metric_definition`), returned `4` resolved Qdrant document citations (`doc:c73e683365a911d8:2`, `doc:e09eff4f21d1feb2:1`, `doc:cf35137f6b70c04d:10`, `doc:e09eff4f21d1feb2:2`) and `8` Python Intelligence metrics (`13` metric evidence items).
- **Live Explicit Devanagari Konkani Translation (`language="kok"`, `output_mode="kok_devanagari"`):**
  - Result: `provider_mode="live_sarvam"`, `HAS_DEVANAGARI=True`, `1,897` translated characters accurately settled in PostgreSQL.
- **Live PostgreSQL Budget Ledger (`ai_monthly_usage`, month `2026-12`):**
  - `embeddinggemma-2`: `10,653` input tokens, `₹0.021306` pre-tax, `reserved=0.000000`.
  - `glm5.3-flash`: `5,462` input tokens, `2,288` output tokens, `1,897` translated chars, `₹3.970698` pre-tax, `reserved=0.000000`.
  - Total committed spend: `₹3.992004` of `₹420.00` monthly hard limit (`soft_alert_triggered=false`, `hard_limit_reached=false`).
- **Live Status & Readiness Endpoints:** `/api/ready` and `/api/v1/gappa/status` report `rag_operational=true`, `rag_status="operational"`, `qdrant_points_count=44`, `llm_provider_configured=true`, `embedding_provider_configured=true`, `embedding_request_successful=true`.
- **Unscoped Account Protection:** Verified `403 SCOPE_DENIED` before geographic scope grant.
- **Browser UI Acceptance:** **BLOCKED** — attempted via Chrome DevTools browser subagent against `http://127.0.0.1:8088`, failed immediately with `ENOENT: no such file or directory, open 'C:\Users\prave\AppData\Local\Google\Chrome\User Data\DevToolsActivePort'` (Chrome remote debugging not enabled on host). Automated browser UI acceptance is **not** claimed; live Nginx → Next.js + FastAPI + Qdrant + Sarvam gateway acceptance passed via authenticated HTTP/cookie/CSRF flows.

---

## 7. Historical Data & Elector Summary Cross-Data Accuracy Correction (2026-12-21)

Added allowlisted tool `get_elector_summary` (`apps/api/src/mapu_api/modules/gappa/tools.py`) backed by `ConstituencyElectorSummary` (`constituency_elector_summaries`, Alembic `34db492753ca`) and `get_elector_summary_report`, updated `classify_tools` & `_build_deterministic_answer` (`orchestrator.py`), and updated `GOA_SYSTEM_PROMPT` (`prompts.py`) to strictly distinguish registered electors, historical electorate, votes polled, operational survey respondents, and verified booth count.

### Live `http://127.0.0.1:8088` Sarvam `glm5.3-flash` Verification

| Prompt | Tools Executed | Provider / Model | Verified Result |
|---|---|---|---|
| `"How many registered electors are there in Mandrem?"` | `get_elector_summary` | `live_sarvam` / `glm5.3-flash` | Returned `32,922` registered electors (`Male: 16,256`, `Female: 16,666`, `Third Gender: 0`) for `Draft Roll 2027` with CEO Goa source, SHA-256 `28e118867447...`, and citation `elector_summary:AC-01-MANDREM:draft:2027`. |
| `"How many people voted in 2022?"` | `get_historical_context_status` | `live_sarvam` / `glm5.3-flash` | Reported `32,723` registered electors (2022) and `votes polled: unavailable` (not zero) due to scanned Form 20 PDF extraction block; citation `historical:context`. |
| `"How many booths are there?"` | `get_operational_overview` | `live_sarvam` / `glm5.3-flash` | Returned `48 booths` from verified booth registry and distinguished operational coverage from registered electors. |
| `"Show historical election performance by booth."` | `get_operational_overview`, `get_historical_context_status` | `live_sarvam` / `glm5.3-flash` | Returned `unavailable` (not zero), explaining 2012/2017 pre-split 46-booth numbering alignment and 2022 scanned Form 20 PDF limitation. |

- **`.\scripts\verify-deployment.ps1`:** **PASS** (`ALL DEPLOYMENT VERIFICATION CHECKS PASSED`: `39` PostgreSQL/API tests passed, `0` skipped; Ruff lint/format clean; Alembic `34db492753ca (head)` with zero drift; `27` public tables; `en=238, kok=238, hi=238` i18n parity; Next.js 15.5.31 production build clean; all `5` Docker containers `running healthy`).
