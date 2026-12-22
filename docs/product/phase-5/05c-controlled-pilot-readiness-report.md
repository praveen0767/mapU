# Phase 5C — Controlled Pilot Readiness & End-to-End Operational Acceptance Report

**Date:** 2026-12-20  
**Branch:** `feature/phase-2a-foundation`  
**Environment:** Local Docker Compose deployment simulation (`http://127.0.0.1:8088` → Nginx `mapu-web-deploy` → FastAPI `mapu-api-deploy` → PostgreSQL 17 `mapu-postgres-dev`), synthetic data only.

---

## 1. Executive Decision

| Scope | Decision | Rationale |
|---|---|---|
| **Limited Synthetic-Data Internal Operational Rehearsal** | **CONDITIONAL GO** | All 5 role journeys, survey lifecycle, Intelligence, 8-sheet XLSX export, RBAC/CSRF, container restart recovery, and backup/restore verified end-to-end through the reverse proxy. Conditional on completing residual Phase 3 UI `useLocale()` wiring and noting live AI/browser checks remain blocked. |
| **Live Field Collection / Real Personal Data / Public Production** | **NO-GO** | Blocked by pending independent Indian legal counsel review, Privacy Owner sign-off on provisional `N=10` suppression, production TLS & managed secrets, live AI/Qdrant integration, and verified Mandrem 48-booth/Form 20 data. |

---

## 2. Role-by-Role End-to-End Acceptance (Live via `http://127.0.0.1:8088`)

All five approved RBAC roles were executed end-to-end through the Docker Nginx reverse proxy using synthetic accounts (all rehearsal artifacts cleaned post-run):

| Role | Status | Direct Evidence |
|---|---|---|
| **ADMIN** | **PASS** | Signed in (`HttpOnly` `mapu_session` + `mapu_csrf`), verified `ADMIN` role, created rehearsal constituency/booths, provisioned all 4 roles + geographic scopes, inspected `/api/v1/audit-events`, signed out (`401` post-logout). |
| **RESEARCHER** | **PASS** | Created, inspected, and published synthetic 4-question instrument (`single_choice`, `multiple_choice`, `yes_no`, `numeric`), queried `/api/v1/intelligence/overview` and `/api/v1/intelligence/community-issues`, generated `/api/v1/reports/preview`, downloaded 8-sheet XLSX via `/api/v1/reports/export.xlsx` (`15,626` bytes, verified via `openpyxl`), checked `/api/v1/gappa/status`, signed out. |
| **COORDINATOR** | **PASS** | Generated synthetic random household reference in authorised booth `RB01`, assigned to scoped field worker, verified `/api/v1/assignments` & `/api/v1/assignments/field-workers`, received `403` on unrelated booth `RB02`, signed out. |
| **FIELD_WORKER** | **PASS** | Viewed `/api/v1/me/assignments`, blocked from Visit 1 pre-consent (`403`), recorded `granted` consent via `/api/v1/consent/active` + `/api/v1/consent/record`, started Visit 1, saved draft (`version_lock 1→2`), resumed draft, submitted Visit 1 (`Idempotency-Key`), started & submitted Visit 2, confirmed 2 `submitted` entries in `/api/v1/me/submissions`, signed out. |
| **AUDITOR** | **PASS** | Read `/api/v1/audit-events` (confirming `report.xlsx_exported` and lifecycle audit events without raw answers) and `/api/v1/ops/metrics`; received `403` on prohibited writes (`POST /users`, `/questionnaires`, `/references`); signed out. |

*Role boundary note:* `Cadre` remains a proposed role (not implemented in backend RBAC). `Common People` remains a separate future public-access design, not an internal account.

---

## 3. Global Multilingual Acceptance

- **Shared `LocaleProvider`, Parity & Typography:** **PASS**
  - `node frontend/scripts/validate-i18n.mjs` passed: `en=86`, `kok=86`, `hi=86` keys (`100%` parity, `fallback_leakage=0`).
  - Built SPA bundle verified containing `कोंकणी` and `हिन्दी`; `LocaleProvider.tsx` persists `mapu_locale` in `localStorage`, updates `<html lang>` and toggles `.font-indic` (`Noto Sans Devanagari`, `line-height: 1.6`) in place without unmounting routes, active forms, booth filters, report settings, or GAPPA drawer.
  - *Disclaimer:* Konkani dictionaries are human-reviewable synthetic fixtures; no professional translation certification is claimed.
- **Full-Application Screen Coverage:** **PARTIAL**
  - Wired to `useLocale()`: `LoginPage.tsx`, `Layout.tsx`, `IntelligenceDashboardPage.tsx` (shell), `ReportingWorkspacePage.tsx` (shell), `GappaDrawer.tsx`.
  - **Untranslated residual English text found:** Phase 3 operational screens (`AdminWorkspacePage`, `AuditorWorkspacePage`, `ConsentScreenPage`, `CoordinatorWorkspacePage`, `FieldWorkerHomePage`, `MySubmissionsPage`, `QuestionnaireEditorPage`, `QuestionnairePreviewPage`, `ResearcherWorkspacePage`, `UnauthorizedPage`, `VisitFormPage`) and Intelligence sub-panels (`CommunityIssuesPanel`, `CoverageAndProgressPanel`, `InsightsAndHistoryPanel`, `OverviewKpiGrid`) do not yet consume `useLocale()`.

---

## 4. GAPPA Operational Acceptance

| Capability | Status | Evidence |
|---|---|---|
| Shell toggle, context display, safe degraded mode | **PASS** | `GappaDrawer.tsx` integrated in `Layout.tsx`; `/api/v1/gappa/status` honestly reports `provider=unconfigured`; `/api/v1/gappa/chat` returns safe degraded response (`HTTP 200`) without fabricating external AI output. |
| Deterministic tools, suppression, allowlist, mocked provider | **PASS** | Verified in `test_gappa.py` & `test_hardening.py` (allowlisted tools, prompt-injection/voter-profiling refusal, citation integrity, `N=10` suppression preserved). |
| PostgreSQL monthly budget persistence & concurrency | **PASS** | `ai_monthly_usage` table persisted in PostgreSQL; 8-thread `SELECT ... FOR UPDATE` test confirms ₹420 hard cap cannot be overspent. |
| Live Sarvam API / Sarvam Translate connectivity | **BLOCKED** | `SARVAM_API_KEY` not configured in local environment. |
| Live Qdrant retrieval | **BLOCKED** | `QDRANT_URL` unconfigured (`qdrant` profile optional); `/api/ready` truthfully reports `qdrant: unconfigured`. |

---

## 5. Mandrem Geographical & Historical Data Audit

- **Constituency Identity (`1 - Mandrem`):** **PASS** (CEO Goa official reference).
- **Downloaded Official Source:** `data/reference/mandrem/raw/mandrem_2022_form20.pdf` (`190,202` bytes, SHA-256 `c453783d4ec2518b321c49d3653410bc2c24fcb4be510d161327ac3aa238a9a1`), tracked in `data/reference/mandrem/manifests/sources.json`.
- **Database Inventory (`mapu_dev`):**
  - Constituencies: `1` (`SYN-PILOT-01 — Synthetic Pilot Constituency 01`).
  - Booths: `1` (`SYN-B01 — Synthetic Booth 01`, `source_reference=synthetic-dev-fixture`).
  - Official Mandrem booths imported: `0` (complete 48-booth inventory remains **UNVERIFIED / PARTIAL**; no fabricated booths inserted).
  - Duplicate / missing Mandrem booth IDs: N/A (`0` Mandrem records imported).
  - `election_events`: `0`; `booth_election_results`: `0` (scanned Form 20 PDF has no embedded text layer; historical context consistently displays `Unavailable`, never `0`).
  - Strict privacy confirmation: `0` electoral-roll records, voter identities, or family trees stored.

---

## 6. Reporting & Excel Export Acceptance

- **Status:** **PASS (API + openpyxl verification) / BLOCKED (interactive Chrome UI download)**
- Live reverse-proxy `POST /api/v1/reports/export.xlsx` returned `15,626` bytes (`application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`).
- `openpyxl` confirmed all 8 worksheets (`Executive Summary`, `Booth Coverage`, `Assignment Progress`, `Survey Completion`, `Community Issues`, `Evidence & Insights`, `Historical Context`, `Data Dictionary & Sources`), `Unavailable` historical context, provisional suppression notices, zero household reference codes leaked, and `report.xlsx_exported` recorded in `/api/v1/audit-events`.
- Interactive Chrome DevTools click-through remains **BLOCKED** by host `DevToolsActivePort` ENOENT.

---

## 7. Operational Rehearsal & Backup/Recovery Evidence

- **Container Restart Recovery:** **PASS** — `docker restart mapu-api-deploy mapu-web-deploy` recovered both containers to `healthy` within ~12s; `/api/ready` returned `ready` (`database=ok`); PostgreSQL state (`1` constituency, `1` booth, `alembic_version=74b6831da0ed`) persisted intact across restart; unrelated containers untouched.
- **Backup & Disposable Restore Drill:** **PASS** — `.\scripts\backup-postgres.ps1` created `backups/postgres/mapu_dev_20261220-110618Z.dump` (`73,338` bytes, SHA-256 `6f1bbae9a395e3fe83f5f8ed0b567c29cfa28fa0474d7d408bd652f09451be81`), verified checksum, restored into disposable `mapu_restore_verify` (`26` public tables, `alembic_version=74b6831da0ed`), and dropped only the disposable DB.

---

## 8. Final Readiness Gate Matrix (12 Categories)

| # | Category | Status | Concrete Evidence / Gate Note |
|---|---|---|---|
| 1 | Product functionality | **PASS** | All 5 role journeys verified end-to-end through Nginx proxy; 31/31 pytest pass. |
| 2 | Authentication and RBAC | **PASS** | Argon2id, HttpOnly cookies, CSRF, MFA, deactivation revocation, 5-role & scope matrix verified. |
| 3 | Survey lifecycle | **PASS** | Consent gate, Visit 1 draft/resume/optimistic lock/idempotent submit, Visit 2, My Submissions verified live. |
| 4 | Intelligence accuracy | **PASS** | Deterministic SQL aggregates, numerator/denominator contracts, `N=10` provisional & complementary suppression verified. |
| 5 | Geospatial data | **PARTIAL** | Synthetic pilot scope verified; Mandrem 48-booth inventory & Form 20 booth results remain **BLOCKED**. |
| 6 | Reporting | **PASS** | Preview + 8-sheet XLSX export + formula sanitization + audit event verified live; interactive Chrome download **BLOCKED**. |
| 7 | GAPPA | **PARTIAL** | Mocked provider, deterministic tools, safety & PostgreSQL budget **PASS**; live Sarvam API & Qdrant **BLOCKED**. |
| 8 | Multilingual completeness | **PARTIAL** | `en`/`kok`/`hi` `86`-key parity & `LocaleProvider` **PASS**; Phase 3 pages & Intelligence sub-panels still contain English text. |
| 9 | Security | **PASS** | Security headers, 1 MiB body limit, `/api/docs=404`, non-root read-only containers, zero secret leakage verified. |
| 10 | Infrastructure | **PARTIAL** | Local Docker Compose simulation **PASS**; production TLS, managed secrets & remote Git CI remain **NOT STARTED / BLOCKED**. |
| 11 | Backup and recovery | **PASS** | Automated `pg_dump -Fc`, SHA-256 verification, disposable restore (`26` tables) & recovery runbook verified. |
| 12 | Privacy and legal governance | **BLOCKED** | Independent Indian legal counsel review and Privacy Owner sign-off on `N=10` suppression remain pending. |
