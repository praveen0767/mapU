# Phase 2A — Core platform schema v1

**Scope:** local PostgreSQL, synthetic-only foundation. No authentication workflows, survey/response tables, household identity data, analytics pipelines, legacy migration or cloud deployment.

## Model boundary

```mermaid
erDiagram
 USERS ||--o{ USER_ROLES : receives
 ROLES ||--o{ USER_ROLES : assigned
 ROLES ||--o{ ROLE_PERMISSIONS : grants
 PERMISSIONS ||--o{ ROLE_PERMISSIONS : included
 USERS ||--o{ USER_GEOGRAPHIC_SCOPES : scoped
 CONSTITUENCIES ||--o{ BOOTHS : contains
 BOOTHS o|--o{ USER_GEOGRAPHIC_SCOPES : narrows
 USERS o|--o{ AUDIT_EVENTS : actor
```

`user_roles` answers **what role** an account has. `user_geographic_scopes` independently answers **where** it may operate: either an explicit constituency scope (`booth_id` null) or a specific booth within the specified constituency. Account creation grants neither role nor geography automatically. Application policies must intersect role permissions with explicit scopes; this schema does not implement the permission engine.

## Tables

| Table | Purpose / safeguards |
|---|---|
| `users` | UUID, unique email, display label, optional password hash for pending account lifecycle, status check (`pending`, `active`, `deactivated`), timestamps. No personal/household survey data. |
| `roles` | Stable role codes; seeded ADMIN, RESEARCHER, COORDINATOR, FIELD_WORKER, AUDITOR. |
| `permissions` | Stable permission codes; vocabulary intentionally unseeded until approved policy codes are defined. |
| `role_permissions` | Composite role/permission key. |
| `user_roles` | Role assignment history with assigning actor, created/revoked time; partial unique index allows only one active grant of each role per user. |
| `constituencies` | UUID, unique code, name, status and optional source reference. No fabricated constituency rows seeded. |
| `booths` | UUID, constituency FK, code unique within constituency, display/status and optional provenance. No booth fixtures created. |
| `user_geographic_scopes` | Explicit user + constituency + optional booth scope, grantor, expiry; composite FK ensures a booth belongs to the same constituency; partial unique indexes prevent duplicate active-equivalent scopes. |
| `audit_events` | Actor, action, target type/UUID, outcome, request ID and timestamp only. No payload/credentials/answers column. Append-only is an application policy to enforce in service permissions. |

Relationships, unique/check/FK constraints and indexes are defined in SQLAlchemy metadata. Relationships use `lazy="raise"` to avoid accidental implicit loads. UUIDs and timestamps are supplied by application defaults. PostgreSQL `RESTRICT` preserves referenced history. Migration seeds only the five approved role definitions.

## Migration and target evidence

- Revision: `2899dbfff238` (`core platform schema v1`), applied to local `mapu_dev` only after it was inspected: public schema contained only the Alembic version table and no application tables/data.
- Verified from `apps/api` using `uv run alembic --config alembic.ini current`, `history`, and `check`: current is `2899dbfff238 (head)`, history contains the single base-to-head revision, and autogenerate reports `No new upgrade operations detected.`
- Migration downgrade drops only revision-created structures and seeded role rows. No legacy SQLite connections or data migration.
- PostgreSQL 17.12 container remains healthy at localhost. Database URL is loaded from ignored `.env.docker`, never printed.

## Tests

Canonical local verification command: `.\scripts\verify-api.ps1` from the repository root. The launcher checks `.env.docker` is ignored and untracked, loads it without printing values, verifies Docker health, runs tests/lint/format and Alembic from `apps/api` with `apps/api/alembic.ini`, and compares the live public table inventory with the expected schema. Latest run: **6 collected, 6 passed, 0 skipped, 0 failed**; Ruff check passed; 79 files formatted; Alembic current is `2899dbfff238 (head)`; one base-to-head history entry; `alembic check` reports no new upgrade operations; exact expected 10 public tables present. The PostgreSQL schema inventory reports 11 foreign keys, 4 unique constraints, 44 check constraints and 5 seeded roles. Docker reports `running healthy`, bound to `127.0.0.1:5432`.

Tests use synthetic UUID-based records in a rolled-back transaction. Duplicate booth code and invalid geographic FK are rejected by PostgreSQL; role FK works; deactivated status and metadata-only audit persist in transaction. One upstream Starlette `TestClient` deprecation warning remains. Installed versions at verification: FastAPI `0.168.3`, Starlette `1.11.1`, httpx `0.29.0`. FastAPI declares `starlette>=1.6.0`; Starlette exposes `httpx2` under its `full` extra and its installed warning is about the deprecated TestClient/httpx path. No dependency change was made because compatibility and upgrade consequences were not established as necessary for this local verification closure. Reassess the warning in a separately scoped dependency update.

## Remaining decisions / dependencies

- Define stable permission codes and role grants from approved product policy before enabling requests.
- Define account provisioning/security workflow before passwords become usable; no auth implemented.
- Decide whether roles are single or multiple per account (schema permits multiple, unique active role grant).
- Add geographic administration/API policy before exposing records.
- Privacy/legal review still gates real data and production; this local synthetic schema does not claim legal compliance.
- No household-reference, assignment, session/MFA, survey or intelligence tables in this first core revision; add only through approved subsequent migrations.
