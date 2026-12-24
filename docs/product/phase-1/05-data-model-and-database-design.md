# 05 — Data model and database design

Proposed PostgreSQL normalized model; no migration created. UUID random IDs; UTC `timestamptz`; FK and check constraints. Household references remain random and pseudonymous. Respondent name is an optional visit field and may be stored only with a separate, timestamped respondent opt-in; no EPIC number, household address, or phone number is collected as respondent identity.

```mermaid
erDiagram
 USER ||--o{ USER_ROLE : has
 ROLE ||--o{ USER_ROLE : grants
 CONSTITUENCY ||--|{ BOOTH : contains
 BOOTH ||--o{ HOUSEHOLD_REFERENCE : scopes
 USER ||--o{ COORDINATOR_ASSIGNMENT : receives
 HOUSEHOLD_REFERENCE ||--o{ COORDINATOR_ASSIGNMENT : assigned
 SURVEY_VERSION ||--|{ QUESTION : contains
 QUESTION ||--o{ QUESTION_OPTION : offers
 HOUSEHOLD_REFERENCE ||--o{ VISIT : has
 USER ||--o{ VISIT : submits
 SURVEY_VERSION ||--o{ VISIT : pins
 VISIT ||--o{ RESPONSE : records
 QUESTION ||--o{ RESPONSE : answers
 RESPONSE ||--o{ RESPONSE_SELECTED_OPTION : selects
 QUESTION_OPTION ||--o{ RESPONSE_SELECTED_OPTION : selected
 USER ||--o{ AUDIT_EVENT : acts
 USER ||--o{ EXPORT_RECORD : requests
```

| Entity | Key fields and constraints |
|---|---|
| users | id UUID PK, email unique, password_hash, active, timestamps; no role column |
| roles / permissions / user_roles / role_permissions | stable code PKs, join-table composite PK |
| constituencies / booths | UUID; unique constituency code; booth unique `(constituency_id,code)` |
| household_references | UUID; booth FK, random unique `reference_code`, status; no direct identifiers |
| coordinator_assignments | UUID; ref and user FKs, valid_from/to, assigning actor; partial unique active assignment per reference |
| survey_versions | UUID, version, status, published_at; unique version; published immutable by service/trigger |
| questions | UUID, version FK, type, required, order; unique `(version_id,order)` |
| question_options | UUID, question FK, stable code/label/order; unique `(question_id,code)` |
| visits | UUID; reference, coordinator, assignment snapshot FK, version, visit_number 1/2, status, consent outcome/time, optional `respondent_name` and `respondent_name_consent_at`, started/submitted; unique `(reference_id,visit_number)`; check status |
| responses | UUID, visit/question FK, structured scalar; unique `(visit_id,question_id)`; no free text by default |
| response_selected_options | response/option FKs, composite unique; validate option's question via composite FK or service constraint |
| audit_events | append-only id, actor, action, object type/id, time, request correlation, limited metadata; never answer payload |
| export_records | requester, scope, filters, status, expiry, storage key, suppression version, audit linkage |

Indexes: assignment `(user_id,valid_to,valid_from)`; refs `(booth_id,status)`; visits `(reference_id,visit_number)` unique and `(coordinator_id,submitted_at)`; response `(visit_id,question_id)` unique; audit `(occurred_at,actor_id,action)`; export `(requester_id,status,expires_at)`. Avoid indexes on response content.

Lifecycle: only consent-given creates a response-bearing visit; refusal records no answers (whether to retain an attempt count is pending). Draft can resume by its authorized coordinator, pinned to published version. Submitted Visit 1 enables Visit 2. Submitted state terminal; correction via audited correction workflow, never overwrite. Assignment changes close old interval; visit preserves assignment snapshot and coordinator. Submission transaction locks visit/reference slot, rechecks assignment, consent, sequence, version, required fields and option ownership, writes and commits; unique constraint resolves races. Draft may be removed under approved retention policy; submitted data deletion follows legal/retention decision and audited process. Retention periods pending. Backup encrypted and restore-tested.

Migration: Phase 2 creates versioned SQL migrations and rollback/forward recovery plan; assess existing SQLite data separately, exclude PII-bearing legacy fields, obtain disposition before any import. No migrations executed in Phase 1.

### Auth and consent additions

Add `sessions(id UUID, user_id FK, token_hash, created_at, expires_at, revoked_at, last_seen_at, device_label nullable)` with token hash only and indexes on `(user_id,revoked_at,expires_at)`. Add `consent_version(id,version,text_locale,approved_at,content_hash)` as immutable approved notice metadata. A consented `visits` row stores `consent_version_id` and `consented_at`; a declined attempt creates no visit or response. Any aggregate refusal counter is a separate, non-identifying entity and remains out of schema until owners approve its purpose/retention. Historical statistics are optional, separately permissioned and not linked to household/visit data.
