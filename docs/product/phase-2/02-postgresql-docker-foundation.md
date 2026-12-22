# PostgreSQL Docker foundation — verified update

Local development only. No legacy SQLite file was opened or changed; no cloud resources were used.

## Runtime

- Docker Engine 29.3.1 / Compose 5.1.1; `postgres:17-alpine`, container `mapu-postgres-dev`, PostgreSQL 17.12.
- Database and least-privilege application login: `mapu_dev`; port binding `127.0.0.1:5432`; named persistent volume `mapu_mapu_postgres_dev`; `unless-stopped`; `pg_isready` health check.
- Generated credential resides in root `.env.docker`; Git exclusion verified with `git check-ignore`. It was never printed or committed.
- `docker compose ps` reports healthy; `pg_isready` accepts connections; `psql` confirmed `current_database=mapu_dev`, `current_user=mapu_dev`. Port mapping verified localhost-only.

## Python connectivity and endpoints

- `apps/api/src/mapu_api/core/config.py` reads `MAPU_DATABASE_URL` from environment without a credential default.
- `core/database.py` creates a SQLAlchemy 2 engine with `pool_pre_ping`, session factory, declarative base and safe `SELECT 1` health check. SQLAlchemy errors return `False`; URL/errors are not returned.
- `/api/health` reports process liveness. `/api/ready` performs a real SQLAlchemy query and returns 503 when DB is absent/unavailable.
- `scripts/dev-api.ps1` silently loads ignored `.env.docker`, checks PostgreSQL readiness, then starts Uvicorn. Run from workspace: `./scripts/dev-api.ps1`.
- Live Uvicorn verification on local port 8010 returned `/api/health` = `ok` and `/api/ready` = `ready`; process was stopped after check.

## Quality and migration state

- Root pytest config `pytest.ini` sets import path and separates `integration` marker.
- `uv run --project apps/api pytest -v` with `MAPU_DATABASE_URL` loaded from `.env.docker`: **3 passed**, including real PostgreSQL `SELECT 1` and readiness response. One Starlette TestClient/httpx deprecation warning remains.
- Ruff checks: `uv run --project apps/api ruff check .` passes; `uv run --project apps/api ruff format --check .` passes.
- Alembic config/environment exists at `apps/api/alembic.ini`, `apps/api/alembic/env.py`, versions directory. With DB URL loaded, `alembic current` connected to PostgreSQL (no revision applied); `alembic history` reports no revisions. **No initial schema migration was created**: approved model specifies a larger product schema, while this milestone asks first foundation but warns against invented schema; entity/constraint subset has not yet been narrowed in an approved Phase 2 implementation decision. No migration has been run.
- PostgreSQL persistence probe used separate disposable DB `mapu_persistence_check`, synthetic row `synthetic-persist-ok`; value was read before and after `docker restart mapu-postgres-dev` and matched. Only that task-created disposable DB was dropped. `mapu_dev` remains present and untouched; named volume retained.

## Files added/updated

`compose.yaml`, ignored `.env.docker` (secret, not tracked), `apps/api/.env.example`, `apps/api/alembic.ini`, `apps/api/alembic/env.py`, `apps/api/alembic/versions/README.md`, `apps/api/src/mapu_api/core/config.py`, `core/database.py`, `api/v1/health.py`, `apps/api/pytest.ini`, two tests, `scripts/dev-api.ps1`, root `pytest.ini`, refreshed `uv.lock`.

Remaining: decide exact approved initial Phase 2 schema before authoring the first migration; resolve the upstream Starlette deprecation when dependency compatibility is reviewed. Authentication and business modules have not started.
