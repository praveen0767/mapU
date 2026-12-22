# Phase 3 Test Report

**Execution Date:** 2026-12-19  
**Database:** PostgreSQL 17.12 (`mapu-postgres-dev`, `127.0.0.1:5432`)

## Backend Integration & Security Suite (`pytest`)
Command:
```powershell
uv run --project apps/api pytest -v
```
Result: **13 passed, 0 failed, 0 skipped** (1 upstream Starlette `TestClient`/`httpx` deprecation warning).

- `tests/test_core_schema.py` (3 passed): constituency/booth unique constraints, role/scope FKs, deactivated account + metadata-only audit.
- `tests/test_database_integration.py` (1 passed): PostgreSQL `SELECT 1` and `/api/ready`.
- `tests/test_health.py` (2 passed): `/api/health` and unconfigured DB readiness 503.
- `tests/test_identity_and_authz.py` (5 passed): unauthenticated rejection, login/CSRF/logout, inactive account + 5-attempt rate limiting (429), TOTP MFA enrollment & pending-session gate, 5-role & geographic scope matrix + Auditor read-only + audit-query self-auditing.
- `tests/test_survey_lifecycle.py` (2 passed): questionnaire validation/immutability/cloning, full 18-step end-to-end two-visit workflow (Admin -> Researcher -> Coordinator -> Field Worker -> Consent -> Visit 1 draft/conflict/resume/submit with `Idempotency-Key` -> Visit 2 -> My Submissions -> Coordinator progress -> Auditor trail -> out-of-scope 404) + zero-response consent refusal path.

## Lint, Format, and Migration Checks
- `uv run --project apps/api ruff check apps/api` — **All checks passed!**
- `uv run --project apps/api ruff format --check apps/api` — **61 files already formatted**
- `uv run alembic --config alembic.ini current` — `22d795a3395c (head)`
- `uv run alembic --config alembic.ini check` — `No new upgrade operations detected.`

## Frontend TypeScript & Production Build
Command:
```powershell
npm --prefix frontend run build
```
Result: **`tsc -b && vite build` exited with code 0** (`✓ 1617 modules transformed`, `✓ built in 3.48s`).
