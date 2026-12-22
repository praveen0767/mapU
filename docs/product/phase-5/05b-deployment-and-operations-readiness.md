# Phase 5B — Deployment Infrastructure, Containerisation & Operational Readiness Report

**Date:** 2026-12-20  
**Branch:** `feature/phase-2a-foundation`  
**Scope:** Local deployment simulation and container/operations preparation using synthetic data only. This report does **not** authorise live production deployment or processing real voter/personal data.

---

## 1. Deployment Architecture

```text
Local Operator / Authorised Access (127.0.0.1:8088)
                     |
                     v
      Nginx Unprivileged Reverse Proxy (mapu-web-deploy, UID 101)
          |                                   |
          v                                   v
  React/Vite Static SPA               FastAPI Python API
  (/usr/share/nginx/html)             (mapu-api-deploy, UID 10001, 2 workers)
                                              |
                            +-----------------+-----------------+
                            |                 |                 |
                            v                 v                 v
                     PostgreSQL 17      Qdrant (optional)  AI Providers (optional)
                   (mapu-postgres-dev)  (profile: qdrant)  (unconfigured -> degraded)
                            |
                            v
               Local Verified Dump Storage
                  (backups/postgres/)
```

All frontend traffic resolves same-origin through `/api/` via Nginx. Secrets remain exclusively backend-side; neither PostgreSQL nor Qdrant is exposed publicly.

## 2. Container Build Details

- **API Container (`apps/api/Dockerfile`):** **PASS**
  - Multi-stage `python:3.12-slim-bookworm` build using pinned `ghcr.io/astral-sh/uv:0.6.14` and `uv sync --frozen --no-dev --no-editable` against `apps/api/uv.lock`.
  - Fixed latent runtime packaging defect discovered during container verification: moved `httpx>=0.28,<1` from `[dependency-groups] dev` to runtime `[project] dependencies` in `apps/api/pyproject.toml` and made `retrieval.py:_repo_root()` container-path safe.
  - Runs as non-root `mapu` (`UID 10001`), read-only root filesystem (`/tmp` tmpfs), `cap_drop: [ALL]`, `no-new-privileges`, `STOPSIGNAL SIGTERM`, graceful 15s shutdown, configurable `MAPU_API_WORKERS` (default `2`), no `--reload`, startup preflight (`python -m mapu_api.core.preflight`), Python stdlib health check (`/api/health`).
  - Protected by `.dockerignore` and `apps/api/.dockerignore`; zero `.env.*` credentials or test files enter the image.
- **Frontend + Reverse Proxy Container (`frontend/Dockerfile`):** **PASS**
  - Multi-stage `node:24-alpine` (`npm ci && npm run build`) into pinned `nginxinc/nginx-unprivileged:1.27-alpine` (`UID 101`), read-only root filesystem with bounded tmpfs mounts (`/tmp`, `/var/cache/nginx`, `/var/run`), `cap_drop: [ALL]`, `no-new-privileges`, `STOPSIGNAL SIGQUIT`, `/nginx-health` liveness check.
  - Zero API credentials or dev servers in the built image.

## 3. Reverse Proxy Design (`deploy/nginx/default.conf`)

- **Status:** **PASS**
- Same-origin `/api/` proxy to `http://api:8000` forwarding `Host`, `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Request-ID`, preserving `HttpOnly` session cookies and `X-CSRF-Token` headers.
- Enforces `server_tokens off`, `client_max_body_size 1m`, SPA fallback (`try_files $uri $uri/ /index.html`), immutable 1-year caching on `/assets/`, `no-cache` on `index.html`, and strict response headers (`X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy`).
- Blocks `/docs`, `/redoc`, `/openapi.json` (and `/api/*` equivalents) with `404`; intercepts `502`/`504` upstream outages with structured JSON `503 UPSTREAM_UNAVAILABLE` while preserving genuine FastAPI `503` readiness payloads.

## 4. Network Exposure & Compose Topology (`compose.deploy.yaml`)

- **Status:** **PASS**
- Separate from development `compose.yaml` (preserved untouched).
- Standalone `compose.deploy.yaml` binds **only** `mapu-web-deploy` to `127.0.0.1:${MAPU_DEPLOY_PORT:-8088}:8080`; `api`, `postgres`, and optional `qdrant` (`profiles: ["qdrant"]`) communicate exclusively over internal bridge network `mapu_internal` with zero host port exposure.
- Layered local simulation (`docker compose -f compose.yaml -f compose.deploy.yaml --env-file .env.deploy up -d`) preserves existing `mapu-postgres-dev`, persistent volume `mapu_mapu_postgres_dev`, and localhost-only `127.0.0.1:5433` for host verification tools while containers connect via `postgres:5432`.
- Unrelated host containers (`bulltrek-timescale`, `fancue_backend_prod`) were never touched.

## 5. Secret & Environment Configuration

- **Status:** **PASS (local simulation) / PARTIAL (staging/prod managed secrets pending)**
- Safe tracked template: `deploy/.env.deploy.example` (whitelisted in `.gitignore`).
- Local simulation secrets stored exclusively in Git-ignored, untracked `.env.deploy`.
- Startup preflight (`apps/api/src/mapu_api/core/preflight.py`) validates `MAPU_ENVIRONMENT`, `MAPU_DATABASE_URL`, Fernet `MAPU_MFA_ENCRYPTION_KEY` (mandatory outside `development`), `MAPU_COOKIE_SECURE=true` in `staging`/`production`, and rejects wildcard `MAPU_CORS_ORIGIN=*` without logging secrets.
- **Future requirement:** Staging and production must inject secrets from an approved managed secret manager (e.g., Google Cloud Secret Manager, AWS Secrets Manager, or HashiCorp Vault) rather than `.env` files.

## 6. Database & Qdrant Dependencies

- **PostgreSQL 17 (`mapu-postgres-dev`):** **PASS** — Healthy on `mapu_mapu_postgres_dev` (`26` public tables, Alembic `74b6831da0ed (head)`, zero drift). No second application database created.
- **Qdrant (`qdrant/qdrant:v1.13.1`):** **PARTIAL / OPTIONAL** — Defined under `compose.deploy.yaml` `profiles: ["qdrant"]` with persistent volume `mapu_qdrant_data` and internal-only networking; left unconfigured by default so core mapU starts cleanly and `/api/ready` truthfully reports `qdrant: unconfigured`.

## 7. Health, Readiness & Operational Metrics

- **Liveness (`GET /api/health`):** **PASS** — Returns `200 {"status":"ok"}`.
- **Readiness (`GET /api/ready`):** **PASS** — Verifies live PostgreSQL connectivity (`503` if unavailable) and reports non-sensitive dependency states (`database`, `qdrant`, `ai_provider`, `config`) with zero credentials or URLs leaked.
- **Operational Metrics (`GET /api/v1/ops/metrics`):** **PASS** — Authenticated `ADMIN`/`AUDITOR`-only endpoint (`401` unauthenticated, `403` non-admin/auditor) exposing bounded HTTP/GAPPA/XLSX/RAG latency and error counters (`core/metrics.py`), SQLAlchemy pool utilisation, and PostgreSQL monthly GAPPA budget utilisation without PII or request bodies.

## 8. CI/CD Status

- **Local Quality Gates (`scripts/verify-deployment.ps1`):** **PASS**
- **GitHub Actions Workflow (`.github/workflows/ci.yml`):** **PARTIAL (created; remote execution pending)** — Configured to run `uv sync --frozen`, Ruff check/format, Alembic migration & drift check, PostgreSQL-backed `pytest`, `validate-i18n.mjs`, `npm run build`, `compose.deploy.yaml` validation, and Docker image builds with zero CI secrets and no auto-deploy. Remote CI execution is **NOT STARTED / PENDING** because no Git remote is currently configured in this repository.

## 9. Backup & Recovery Operations

- **Status:** **PASS**
- Preserved tested Phase 5A script (`scripts/backup-postgres.ps1`) and added operational runbook (`docs/product/phase-5/backup-recovery-runbook.md`) documenting `pg_dump -Fc`, SHA-256 verification, disposable `mapu_restore_verify` drills, Alembic head confirmation, safe swap-based recovery, and retention recommendations.

## 10. Local Deployment Simulation Results (`http://127.0.0.1:8088`)

| Check | Status | Direct Evidence |
|---|---|---|
| 1. Frontend SPA root & security headers | **PASS** | `GET /` → `200`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `CSP: default-src 'self'...` |
| 2. Login page SPA route fallback | **PASS** | `GET /login` → `200` serving SPA `index.html` |
| 3. Fingerprinted static assets & caching | **PASS** | `/assets/index-DKmOx-Ds.js` & `.css` → `200`, `Cache-Control: public, max-age=31536000, immutable` |
| 4. Same-origin `/api` routing & docs block | **PASS** | `/api/health` → `200`, `/api/docs` → `404` |
| 5. Cookie authentication | **PASS** | `POST /api/v1/auth/login` set `HttpOnly` `mapu_session` + `mapu_csrf`; `GET /api/v1/auth/session` → `200` |
| 6. CSRF enforcement | **PASS** | `POST /api/v1/reports/export.xlsx` rejected with `403` without `X-CSRF-Token`, succeeded with token; CSRF logout revoked session (`401`) |
| 7. Intelligence API | **PASS** | `GET /api/v1/intelligence/overview` → `200` |
| 8. Reporting preview API | **PASS** | `GET /api/v1/reports/preview` → `200` (`historical_context.status = unavailable`) |
| 9. XLSX workbook export via proxy | **PASS** | `POST /api/v1/reports/export.xlsx` → `200` (`15,171` bytes), `openpyxl` verified all 8 worksheets |
| 10. GAPPA degraded status & ops metrics | **PASS** | `/api/v1/gappa/status` reported `provider=unconfigured`; `/api/v1/ops/metrics` returned live HTTP/XLSX/pool metrics |
| 11. Multilingual `en`/`kok`/`hi` | **PASS** | Built JS bundle verified containing `कोंकणी` and `हिन्दी`; `validate-i18n.mjs` passed (`86` keys each, `fallback_leakage=0`) |
| 12. Readiness dependency reporting | **PASS** | `/api/ready` reported `database=ok`, `qdrant=unconfigured`, `ai_provider=unconfigured`, `config=ok (local_deploy)` |

## 11. Outstanding Staging / Production Requirements

- **TLS / HTTPS Termination (`BLOCKED / NOT STARTED`):** Required at external ingress/load balancer before staging/production (`MAPU_COOKIE_SECURE=true`).
- **Managed Secret Store (`BLOCKED / NOT STARTED`):** Replace flat `.env` files with a managed secret store.
- **Git Remote & Remote CI Execution (`NOT STARTED`):** Configure repository remote to activate `.github/workflows/ci.yml`.
- **Live External AI & Qdrant Credentials (`BLOCKED`):** `SARVAM_API_KEY`, Sarvam Translate, and live Qdrant indexing remain unconfigured.
- **Interactive Browser Smoke Check (`BLOCKED`):** Host Chrome DevTools remote debugging remains unavailable (`DevToolsActivePort` ENOENT).
- **Mandrem Form 20 Extraction (`BLOCKED`):** Scanned PDF lacks embedded text layer.

## 12. Legal & Privacy Blockers

- **Independent Indian Legal Counsel Review:** **BLOCKED (Pending)**
- **Privacy Owner Approval of Provisional `N=10` Suppression Threshold:** **BLOCKED (Pending)**

**Overall Readiness Verdict:** **LOCAL DEPLOYMENT SIMULATION PASS — NOT AUTHORISED FOR PRODUCTION OR LIVE PERSONAL DATA.**
