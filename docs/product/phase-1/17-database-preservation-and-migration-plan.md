# 17 — Database preservation and migration plan

**No backup or migration was performed.** Source databases remain untouched. Counts are approximate point-in-time counts; no personal row values were read.

| Source | Size / metadata | Provenance, owner, sensitivity | Dependencies |
|---|---|---|---|
| `D:\mapU\backend\data\mapu.db` | SQLite 3.54.1; 4,096 bytes; 20 households, 3 users, 24 visits, 244 responses, 244 selected options; `integrity_check=ok`, FK violations 0 | Unknown owner/provenance; restricted, likely personal and survey data due schema | `DB_PATH` in backend config; `getDb()` reads configured DB; migration/seed run at startup |
| `D:\mapU\backend\data\fieldpulse.db` | SQLite 3.54.1; 147,456 bytes; 21 households, 3 users, 26 visits, 268 responses, 264 selected options; `integrity_check=ok`, FK violations 0 | Unknown owner/provenance; restricted, likely personal and survey data due schema | same runtime dependency; exact active DB unknown because `.env` not read |

Both have WAL/SHM sidecars. Application schema includes tables `users`, `areas`, `households`, `household_assignments`, `survey_versions`, `questions`, `question_options`, `visits`, `responses`, `response_selected_options`, `schema_migrations`; reporting views `v_household_status`, `v_submitted_option_responses`. Integer autoincrement PKs; declared FKs as schema; unique email, household code, version number, `(household_id,visit_number)`, `(visit_id,question_id)`, `(response_id,option_id)`; partial unique active assignment index. Schema details also in [audit](16-existing-mvp-audit.md). Integrity checks are observational only and do not establish privacy/compliance or data authority.

## Approval and backup procedure (future; not executed)

Data Owner first identifies custodian, purpose, authority, sensitivity, retention, authoritative file and whether any real respondents exist. Until then retain both files and sidecars, restrict access; no transfer/deletion. Approved backup: quiesce all application writers; use SQLite Online Backup API (e.g. `better-sqlite3` backup API) into a new access-restricted encrypted destination, not a live file copy; record source/destination hashes and UTC metadata; run `PRAGMA integrity_check` and `foreign_key_check` on backup; restore into isolated new path and verify counts/schema/integrity. Separate custodian and access log; exclude from Git; retention approved. No live restore over source. Rollback means switch application to preserved prior DB only under incident/change procedure after quiescence; this restores old state and can lose post-cutover writes, so require reconciliation and owner authorization.

## Proposed mapping (only after approval)

| SQLite source | PostgreSQL target | Conversion / validation |
|---|---|---|
| users | users + user_roles | INTEGER IDs map via stable legacy-ID crosswalk to UUID; preserve password hashes only if algorithm compatibility and account reset policy approved; role map only admin/coordinator, unresolved new roles |
| areas | constituencies/booths | No safe automatic mapping: area is not verified booth; owner-approved mapping required |
| households | household_references | Do NOT migrate household_name/contact_number/address; new random reference ID; preserve old code only if approved, random/nonsemantic and unlinkable; quarantine otherwise |
| household_assignments | coordinator_assignments | Map household/user via crosswalk; timestamps to `timestamptz`; close intervals; flag overlaps/orphans |
| survey_versions | survey_versions | Map IDs; statuses draft/active/archived; freeze published content after review |
| questions | questions | Map IDs; preserve question type/order/required; review free text and content for privacy |
| question_options | question_options | Map IDs and parent question; detect duplicate/order conflicts |
| visits | visits | Map reference/user/version crosswalk; preserve visit number/status/times; notes excluded pending privacy decision; require assignment snapshot and consent provenance—legacy lacks explicit consent, so cannot import response-bearing visit without approved basis and handling |
| responses | responses | Map visits/questions; validate answer shape, requiredness; exclude from migration unless specifically approved |
| response_selected_options | response_selected_options | Map response/option IDs; ensure selected option belongs to response question; reject orphan/mismatch |
| schema_migrations/views | migration ledger/report queries | Do not copy SQLite migration ledger/views; recreate approved PostgreSQL migrations and aggregate projections |

Types: INTEGER IDs → UUID crosswalk; SQLite TEXT timestamps → parsed UTC `timestamptz` with invalid values quarantined; integer booleans → boolean; checks/enums → PostgreSQL constraints; SQLite partial unique active assignment index → partial unique PostgreSQL index. Reconcile FK graph and `ON DELETE` semantics; prefer immutable historical references/restrict deletion. Never dual-write.

Validation on an approved redacted copy: schema inventory, row counts by table, PK uniqueness, null/check violations, all FK anti-joins, option-question consistency, duplicate visit slots, V2 without submitted V1, draft/submitted timestamp consistency, assignment overlap, status distribution, and approved aggregate totals. Document rejected rows and obtain Data Owner sign-off. Rollback triggers include reconciliation mismatch, unexplained row loss, failed security review, unacceptable latency or failed restore. Keep original read-only until retention/disposition sign-off.
