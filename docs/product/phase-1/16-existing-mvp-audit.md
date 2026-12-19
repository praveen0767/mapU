# Existing MVP implementation audit (read-only)

Reviewed source/package/schema and SQLite metadata on 2026-12-19. No record values were selected, printed, exported, or copied. Database files were opened read-only solely for table names and counts. Treat counts as volatile local-workspace evidence, not production totals. No DB backup was performed.

## Reusable implementation

- Frontend `Layout` provides responsive coordinator top navigation and admin sidebar/mobile bottom nav; `VisitStatusBadge` and `getHouseholdStageLabel` encode current workflow status; `AuthContext` handles login state; `api/client` centralizes fetch/error handling/CSV downloads; React Router protects role routes. Pages cover coordinator survey and submissions, household profile/form, admin dashboard, references/households, coordinators, survey builder and exports.
- Backend modules are Express routers for auth, areas, coordinators, households, assignments, surveys, visits, analytics, exports and admin; `visitService` validates/persists drafts and submissions; `analyticsService` calculates overview, categories, comparison and trends; middleware authenticates JWT and guards admin; migration runner and seed module initialize local SQLite.
- Current API mounts `/api/auth`, `/areas`, `/coordinators`, `/households`, `/assignments`, `/surveys`, `/visits`, `/analytics`, `/exports`, `/admin`; route inventory is in source. Exports include household, response, assignment, visit and area CSV endpoints. These are current contracts, not approved future contracts.
- Schema: users, areas, households, household_assignments, survey_versions, questions, question_options, visits, responses, response_selected_options, schema_migrations and two reporting views. Foreign keys enabled; SQLite WAL and 5s busy timeout; unique `(household_id,visit_number)` and active assignment partial uniqueness. Visit service checks V2 sequence and required answers inside DB transaction.

## Existing local database evidence

Files present: `backend/data/mapu.db` (4,096 bytes) and `backend/data/fieldpulse.db` (147,456 bytes), plus `-wal`/`-shm` sidecars for both. Read-only table counts:

| Table | mapu.db | fieldpulse.db |
|---|---:|---:|
| users | 3 | 3 |
| areas | 3 | 3 |
| households | 20 | 21 |
| household_assignments | 20 | 21 |
| survey_versions | 1 | 1 |
| questions | 12 | 12 |
| question_options | 42 | 42 |
| visits | 24 | 26 |
| responses | 244 | 268 |
| response_selected_options | 244 | 264 |
| schema_migrations | 1 | 1 |

These are two distinct databases with differing row counts. Runtime config selects a DB through `DB_PATH`; `.env.example` documents variable names only. Actual `.env` values were not inspected. Determine authoritative file, provenance, ownership, retention and whether local/demo/real respondent data before any migration. Household schema stores names, address, phone; visit schema stores notes; exports can include identities and raw answers. Do not disclose/replicate record content. Retain originals unchanged pending owner-approved disposition.

## Authentication, functionality, debt and migration risk

Authentication uses bcryptjs password hashes and stateless JWT bearer tokens. Token is stored in browser `localStorage`; logout only clears client token; no server revocation, MFA or session inventory. Roles are only admin/coordinator. Some router admin guards exist; current API contracts and object authorization require a separate endpoint-by-endpoint review before reuse. React role guards are not security boundaries.

Existing functionality: login, coordinator assigned-household workflow, drafts/resume, two numbered visits, question/version admin, CRUD/import for households, coordinator/assignment administration, dashboard analytics and CSV export. Current product conflicts with new privacy scope: direct household identifiers and raw survey-response exports; no consent gate, five roles, explicit retention, audit event ledger, aggregate suppression or export expiry. Current design uses generic bright blue/slate, not approved logo palette.

Migration risks: two DB files may represent divergent local/demo datasets; SQLite WAL sidecars mean a plain file copy during writes may be inconsistent; numeric IDs, SQLite datetime/text/check/index semantics, partial indexes/views, FK behavior and `INSERT OR ...` patterns differ from PostgreSQL; uniqueness and concurrent write behavior change; JWT/localStorage clients break if session model changes; `/api` route payloads/UI coupling and CSV consumers may depend on current shapes; PII/raw answers must not migrate by default. Existing UI/service components can be adapted incrementally behind interfaces, but every reused function needs privacy and authorization review.

## Recommended option: C — hybrid migration

Retain and review the React/Vite UI, route concepts and selected Express domain logic; introduce PostgreSQL as authoritative target, explicit modular boundaries, privacy-minimized schema and hardened session/authorization controls. Keep Express for initial adapter only if it enables incremental delivery; do not adopt NestJS solely for framework preference. Confirm engineering team familiarity before choosing NestJS. This option minimizes frontend rewrite, preserves tested workflow concepts, and avoids treating the current SQLite schema/data as a safe product foundation.

Effort planning (engineering estimate, not commitment): A hardening in place ~4–7 person-weeks but leaves SQLite operational constraints and significant schema/security work; B full React retention + NestJS/PostgreSQL rewrite ~10–16 person-weeks with greatest API and workflow compatibility break; C staged React + selected Express reuse + PostgreSQL migration/modularization ~7–12 person-weeks, moderate compatibility work and added temporary dual-stack complexity. Estimates exclude legal/privacy cleanup, unknown data reconciliation, procurement and pilot. C requires API contract tests and a bounded deprecation period; no dual-write. PostgreSQL becomes sole write authority at cutover; SQLite remains read-only archived backup until owner-approved retention/deletion.

## Preservation and Git prerequisites

Before Phase 2: initialize/restore a Git repository from owner-controlled source, identify branch and commit baseline, record current working-tree changes, commit or archive user changes only with owner direction, protect secrets and database files. Do not initialize Git or stage/commit without approval. For each SQLite DB, stop app/writers, use SQLite online backup API or `VACUUM INTO` to a restricted encrypted destination, include integrity check and hash, store separately with access log, verify restore on a copy, and retain WAL-consistent snapshot. Record custodian, date, encryption, retention and restore result; never commit DB/backups. No destructive conversion; test migration on redacted copy, reconcile counts/constraints, obtain owner sign-off, define rollback/cutover, and retain untouched original until approved disposal.

Official logo `D:\mapU\logo.png` remains present and unchanged.
