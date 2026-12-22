# mapU — Phase 3: Core Survey MVP Implementation Report

**Date:** 2026-12-19  
**Branch:** `feature/phase-2a-foundation`  
**Scope:** Local development with synthetic data only. No production deployment, no real survey data, no electoral-roll data, and no legal/regulatory certification claimed.

---

## 1. Architecture and Module Boundaries

All backend functionality is implemented in the Python + FastAPI modular monolith under `apps/api/src/mapu_api/`:

- `core/`: `config.py`, `database.py`, `security.py` (Argon2id hashing, opaque token generation, SHA-256 token hashing, Fernet TOTP secret encryption), `errors.py` (standardized `{code, message, requestId, details?}` responses).
- `modules/identity/`: `models.py` (`UserSession`, `UserMfa`, `AuthRateLimitEvent`), `ports.py` (`PasswordResetDeliveryPort`), `schemas.py`, `service.py`, `dependencies.py` (HttpOnly cookie session + CSRF + MFA gate), `router.py`.
- `modules/access_control/`: `policy.py` (5 roles + 17 canonical permissions), `dependencies.py` (`require_permission`, `require_any_role`, `get_authorized_booth_ids`, `assert_booth_in_scope`), `schemas.py`, `service.py`, `router.py`.
- `modules/organisation/`: `models.py` (Phase 2A core tables), `schemas.py`, `service.py`, `router.py` (scoped constituencies and booths).
- `modules/questionnaires/`: `models.py` (`SurveyVersion`, `Question`, `QuestionOption`), `schemas.py`, `service.py` (draft/in_review/published/retired lifecycle, immutability, cloning, validation), `router.py`.
- `modules/assignments/`: `models.py` (`HouseholdReference`, `Assignment`), `schemas.py`, `service.py` (random non-semantic `HH-*` references, scoped worker assignment, reassignment), `router.py`.
- `modules/consent/`: `models.py` (`ConsentVersion`, `ConsentDisposition`), `schemas.py`, `service.py` (consent-first gate & zero-response refusal path), `router.py`.
- `modules/surveys/`: `models.py` (`Visit`, `Response`, `ResponseSelectedOption`), `schemas.py`, `service.py` (Visit 1 & Visit 2 lifecycle, PostgreSQL draft save/resume with `version_lock`, `Idempotency-Key` submission, My Submissions), `router.py`.
- `modules/audit/`: `schemas.py`, `service.py` (`record_audit_event`), `router.py` (`GET /api/v1/audit-events`, self-auditing queries).
- `seed_synthetic.py`: Idempotent local-development synthetic data seeder (`SYN-PILOT-01`, `SYN-B01`, and 5 synthetic role accounts).

---

## 2. Database Tables and Migrations

Alembic history preserves `2899dbfff238` and adds two incremental migrations:

1. `2899dbfff238` (`core platform schema v1` — preserved intact)
2. `3c1dee9124a3` (`identity sessions mfa and permissions`):
   - Added `user_sessions`, `user_mfa`, `auth_rate_limit_events`.
   - Seeded 17 `permissions` and `role_permissions` for `ADMIN`, `RESEARCHER`, `COORDINATOR`, `FIELD_WORKER`, `AUDITOR`.
   - Meaningful `downgrade()` removes seeded rows and drops revision tables.
3. `22d795a3395c` (`questionnaires assignments consent visits and responses`):
   - Added `survey_versions`, `questions`, `question_options`, `household_references`, `assignments`, `consent_versions`, `consent_dispositions`, `visits`, `responses`, `response_selected_options`.
   - Seeded `consent_versions` (`v1-en-synthetic`) for local synthetic development.
   - Meaningful `downgrade()` removes seeded consent row and drops revision tables.

`alembic check` reports `No new upgrade operations detected.`

---

## 3. Core Workflow Behavior

- **Authentication & Authorization:** Argon2id password hashing (`argon2-cffi`), DB-backed opaque HttpOnly cookie sessions (`mapu_session`), double-submit + server-bound CSRF (`mapu_csrf` + `X-CSRF-Token`), TOTP MFA (`pyotp` + Fernet-encrypted secrets), DB-backed login rate limiting (5 failures / 15 min), account deactivation immediately revoking all active sessions, and deny-by-default RBAC + hierarchical geographic scope enforcement.
- **Questionnaire Lifecycle:** Draft creation, structured question types (`single_choice`, `multiple_choice`, `yes_no`, `numeric`, `short_structured`), `visit_stage` (`visit_1`, `visit_2`, `both`), validation, review submission, publication, cloning to new draft revision, and strict immutability (`409 VERSION_IMMUTABLE`) for published/retired versions.
- **Consent Behavior:** Voluntary consent notice (`GET /api/v1/consent/active`) precedes any visit creation. Declining (`outcome="declined"`) records only `ConsentDisposition`, closes the assignment as `declined`, creates zero `Visit` or `Response` rows, and permanently blocks Visit 1 creation (`409 CONSENT_DECLINED`).
- **Two-Visit & Draft/Resume Workflow:** Visit 1 requires `ConsentDisposition(outcome="granted")`. Drafts persist in PostgreSQL with optimistic concurrency (`version_lock`), returning `409 VERSION_CONFLICT` on stale writes. Visit 2 requires Visit 1 `status == "submitted"` and pins the same `survey_version_id`. Submissions support `Idempotency-Key`.
- **My Submissions:** Field Workers view their own visit drafts, submission statuses, timestamps, and next actions via `GET /api/v1/me/submissions`.

---

## 4. Frontend Implementation

The React + Vite + TypeScript frontend (`frontend/src/`) was updated to:
- Use cookie-based session + CSRF authentication (`credentials: 'include'`, `X-CSRF-Token` header) instead of `localStorage` tokens.
- Apply the mapU institutional palette (`#0B1F49`, `#061637`, `#102A5C`, `#EAF0F8`, `#D4B875`, `#76591F`, `#A1130C`, `#F5F7FB`) and byte-for-byte copied `frontend/public/logo.png`.
- Provide role-based workspaces: `LoginPage` (with MFA challenge), `AdminWorkspacePage`, `ResearcherWorkspacePage`, `QuestionnaireEditorPage`, `QuestionnairePreviewPage`, `CoordinatorWorkspacePage`, `FieldWorkerHomePage`, `ConsentScreenPage`, `VisitFormPage`, `MySubmissionsPage`, `AuditorWorkspacePage`, and `UnauthorizedPage`.
- `npm --prefix frontend run build` (`tsc -b && vite build`) passes with zero errors.

---

## 5. Known Limitations & Remaining Legal/Authorization Gates

- **Legal & Compliance Gates:** Qualified Indian Counsel review, Privacy Owner sign-off, Product Owner sign-off, and production authorization remain `PENDING` (see `docs/product/phase-1/APPROVAL-WORKSPACE/`). No production use or real survey data collection is authorized.
- **Email Delivery Port:** `UnconfiguredPasswordResetDelivery` is a fail-closed interface; no external email service is configured in local development.
- **Frontend Automated Browser Tests:** TypeScript compilation and Vite production build are verified; Playwright end-to-end UI tests were not added in this pass (backend integration tests exercise the full API + PostgreSQL stack).
- **Root Ruff Check:** Pre-existing uncommitted `data_get.py` at repository root fails `ruff check .` (preserved untouched per instructions); `ruff check apps/api` and `ruff format --check apps/api` pass with zero issues.
