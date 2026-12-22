# mapU — Mandrem Community Research Questionnaire Integration Report

**Date:** 2026-12-21  
**Branch:** `feature/phase-2a-foundation`  
**Scope:** Phase 3 Questionnaire Engine, Surveyor Workflow, Intelligence Aggregation, Reporting & Next.js UI  
**Database Migrations Added:** `0` (reuses existing JSONB `questions.validation_rules`)

---

## 1. Approved Five-Question Community Research Instrument (`MANDREM-COMM-RES`)

Implemented in `apps/api/src/mapu_api/modules/questionnaires/templates.py` and exposed to authorised Researchers/Admins via `GET /api/v1/questionnaires/templates/mandrem-community-research`:

| Order | Key | Visit Stage | Type | Validation Rules | Options |
|---|---|---|---|---|---|
| 1 | `major_community_issues` | `visit_1` | `multiple_choice` | `min_selections: 1` | 10 approved local issue categories |
| 2 | `first_priority_issue` | `visit_1` | `single_choice` | Required | Same 10 approved issue categories |
| 3 | `second_priority_issue` | `visit_1` | `single_choice` | `must_differ_from: first_priority_issue` | Same 10 approved issue categories |
| 4 | `community_engagement_channels` | `visit_2` | `multiple_choice` | `min_selections: 1` | 6 civic discussion channels |
| 5 | `civic_participation_access` | `visit_2` | `multiple_choice` | `min_selections: 1` | 6 accessible participation forms |
| 6 | `public_service_priorities` | `visit_2` | `multiple_choice` | `min_selections: 1` | 8 public-service improvement areas |

- **Local Draft Seed:** Created `MANDREM-COMM-RES` v1 in `draft` status (`id=a0656ba1-f698-4b48-bcd7-b395fa20f652`) via `apps/api/scripts/seed_mandrem_questionnaire_draft.py`. Existing published questionnaires were not silently altered; Researcher/Admin review and publication are required before field deployment.

## 2. Backend & Survey Lifecycle Enforcement

- **Questionnaire validation (`questionnaires/service.py`):** Validates `must_differ_from` references and `min_selections` bounds during draft creation, update, review submission, and publication.
- **Survey cross-question enforcement (`surveys/service.py`):** Enforces `must_differ_from` on both draft save (`PUT /visits/{id}/draft`) and submission (`POST /visits/{id}/submit`), returning HTTP `422` (`DUPLICATE_PRIORITY_CHOICE`) if `second_priority_issue == first_priority_issue`. Also enforces `min_selections` / `max_selections` on `multiple_choice` questions.
- **Preserved lifecycle guarantees:** Booth-scoped assignments only, mandatory voluntary consent gate, declined consent creates zero visit/response rows, Visit 2 blocked before Visit 1 submission, optimistic `version_lock`, idempotent `Idempotency-Key` submission, and immutable version pinning across both visits.

## 3. Intelligence & Excel Reporting Integration

- `QuestionIssueDistribution` (`intelligence/schemas.py`, `intelligence/services.py`) aggregates all 6 structured questions via SQL `GROUP BY` with `survey_version_id`, `survey_code`, `survey_version_number`, `source_reference` (`survey_version:<code:vN:key>`), numerator, denominator, reporting period, comparison period, and provisional N=10 primary/complementary suppression.
- `Community Issues` worksheet in `reports/xlsx_generator.py` includes Column I `Source Reference` alongside suppressed/visible aggregate counts without exposing raw individual responses or household reference codes.

## 4. Next.js Frontend & Trilingual i18n

- `ResearcherWorkspacePage.tsx`: Added one-click **Create Mandrem 5-Question Draft** template loader (`POST /api/v1/questionnaires`).
- `QuestionnaireEditorPage.tsx` & `QuestionnairePreviewPage.tsx`: Displays `must_differ_from` validation badges.
- `VisitFormPage.tsx`: Live client-side duplicate priority-choice blocking/warning, required-field validation, and localized controls.
- `CommunityIssuesPanel.tsx`: Displays `Questionnaire Version` and `Source Reference` metadata.
- **Multilingual parity (`validate-i18n.mjs`):** `en=200, kok=200, hi=200` keys (`100%` parity, `fallback_leakage=0`).

## 5. Strict `PARCEM.pdf` Privacy & Legal Boundary

- `D:\mapU\PARCEM.pdf` was **NOT** opened, read, OCR'd, extracted, imported, indexed, or referenced in PostgreSQL, Qdrant, GAPPA, Intelligence, or Reporting.
- Zero personal contact names, telephone numbers, political influence graphs, or individual government-support classifications were created. Any future processing of personal organisational contact records remains strictly gated on independent legal authority, purpose limitation, notice, retention controls, and privacy sign-off.

## 6. Verification Evidence

- `apps/api/tests/test_mandrem_questionnaire.py`: **PASS** against live PostgreSQL 17 — verifies template load, draft creation, review, publication RBAC (Field Worker 403), published immutability (409), consent refusal (0 responses), Visit 2 before Visit 1 block (409), duplicate priority choice rejection (422 `DUPLICATE_PRIORITY_CHOICE`), draft save/stale lock (409)/resume, idempotent submission, version pinning across v1→v2 publish, 12-household SQL aggregation across all 6 questions with `source_reference`, N=10 primary & complementary suppression, cross-constituency 403 denial, Surveyor Intelligence/Report 403 denial, and 8-sheet XLSX export.
- Full API suite (`verify-api.ps1`): **37 passed, 0 skipped**, Ruff check/format clean, Alembic `74b6831da0ed (head)`, 0 new migrations.
