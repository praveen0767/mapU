# mapU — 2026 Enterprise UI Transformation Report

**Date:** 2026-12-21  
**Branch:** `feature/phase-2a-foundation`  
**Frontend:** Unified Next.js 15.5.31 App Router (`output: 'standalone'`)  
**Backend:** FastAPI + PostgreSQL 17 + Qdrant `v1.13.1` + Live Sarvam GAPPA  
**Gateway:** `http://127.0.0.1:8088` (Nginx unprivileged reverse proxy)

---

## 1. Executive Summary

The unified Next.js 15 mapU frontend was transformed from a basic administrative portal into a cohesive, high-craft 2026 enterprise geospatial intelligence and administration experience while strictly preserving every existing FastAPI endpoint, PostgreSQL 17 schema/migration (`74b6831da0ed`), Qdrant RAG collection (`44` vectors), RBAC boundary, consent workflow, and trilingual architecture (`en`, `kok`, `hi`).

- **Zero backend rewrites or schema mutations:** `apps/api` models, migrations, RBAC, and Intelligence/Reporting engines remain untouched.
- **Zero paid Sarvam token spend during UI transformation:** Existing live Qdrant vectors (`44`) and previously verified live GAPPA session records remain preserved.
- **Full automated deployment verification:** `.\scripts\verify-deployment.ps1` exited `0` (`ALL DEPLOYMENT VERIFICATION CHECKS PASSED`), with `37/37` API tests passing, `238/238/238` trilingual key parity, `0` TypeScript errors, all `5` Docker containers `running healthy`, and sub-50 ms live route latencies through `http://127.0.0.1:8088`.
- **Honest browser screenshot status:** Automated Chrome DevTools viewport screenshots (`1440×900`, `1920×1080`, `1024×768`, mobile) are **BLOCKED** by host Chrome remote debugging configuration (`ENOENT: C:\Users\prave\AppData\Local\Google\Chrome\User Data\DevToolsActivePort`) and are not claimed as executed.

---

## 2. Design System & Enterprise Primitives

Retained the authoritative mapU visual identity and `/logo.png` while establishing disciplined 2026 enterprise density, hairline borders, tabular numerals, and Latin (`Inter`) + Devanagari (`Noto Sans Devanagari`) typography.

| Component / Token Layer | File | Delivered Capabilities |
|---|---|---|
| **Design Tokens & Shadows** | `frontend/tailwind.config.js` | Retained brand palette (`#061637`, `#0B1F49`, `#102A5C`, `#D4B875`, `#E0D0A8`, `#76591F`, `#A1130C`, `#F5F7FB`, `#172033`, `#667085`, `#E2E7EF`) and added restrained enterprise elevation scale (`shadow-xs`, `shadow-card`, `shadow-elevated`, `shadow-drawer`). |
| **Global Hairline & Typography CSS** | `frontend/src/app/globals.css` | Added `.mapu-panel`, `.mapu-table-th`, `.mapu-table-td`, refined scrollbars, tabular numbers, and Devanagari line-height parity for Konkani and Hindi. |
| **Reusable UI Primitives** | `frontend/src/components/ui/EnterprisePrimitives.tsx` | Created `PageHeader`, `StatusPill`, `CircularRing`, `KpiTile`, `SkeletonBlock`, `TableSkeleton`, `SlideOverDrawer`, and `ConfirmDialog` for consistent spacing, loading skeletons, accessible modals/drawers, and circular KPI gauges across all workspaces. |

---

## 3. Transformed Workspaces & Interaction Architecture

### A. Global Enterprise Application Shell (`frontend/src/components/Layout.tsx`)
- **Collapsible Grouped Sidebar:** Institutional sections (`WORKSPACE`, `OPERATIONS`, `REPORTING`, `GOVERNANCE`) with `localStorage`-persisted collapse state, active navy/gold rail indicators, responsive mobile drawer, and bottom mobile action bar.
- **Top Command Bar:** Contextual breadcrumbs, active geographic scope pill (`AC-01-MANDREM` / authorised constituency), live **System Status Popover** backed by `/api/ready` (PostgreSQL, Qdrant, GAPPA LLM readiness & freshness timestamp), trilingual selector (`English`, `कोंकणी`, `हिन्दी`), and persistent **GAPPA Copilot Launcher** with live RAG indicator dot.
- **Global Command Palette (`Ctrl+K` / `⌘K`):** Instant keyboard-driven navigation across authorised routes, language switching, and GAPPA launcher without losing workspace state.

### B. Priority #1 — Admin Command Centre (`frontend/src/screens/AdminWorkspacePage.tsx`)
- **Executive 4-KPI Summary Strip:** Active/total accounts with `CircularRing` gauge, verified Mandrem 48-booth inventory with duplicate check, real questionnaire published/draft totals, and live dependency health summary.
- **Full-Width Accounts Table:** Debounced (`useDeferredValue`) search, role/status filter chips, column sorting, toggleable column visibility menu, pagination, and zero inline cramped forms.
- **Account Detail Slide-Over (`frontend/src/components/admin/AccountDetailDrawer.tsx`):** Right-side inspection drawer for live role assignment/revocation, geographic scope grant/revoke, account activation/deactivation protected by `ConfirmDialog`, and direct navigation to `/auditor`.
- **5-Step Account Creation Wizard (`frontend/src/components/admin/CreateAccountWizard.tsx`):** Guided `Identity → Role → Scope → Security → Review` drawer executing real sequential `POST /users`, `/roles`, and `/scopes` calls with live password-strength feedback (never pre-populated or persisted in browser storage).
- **5-Role RBAC Capability Matrix:** Explicit permissions matrix covering `ADMIN`, `RESEARCHER`, `COORDINATOR`, `FIELD_WORKER`, and `AUDITOR`, plus the documented non-active proposed `CADRE` boundary row.
- **Constituency & 48-Booth Registry:** Searchable verified Mandrem `AC01-001`..`AC01-048` inventory with slide-over creation drawers for new constituencies/booths.
- **System Health & Telemetry Tab:** Real-time `/api/ready`, `/api/v1/gappa/status`, and `/api/v1/ops/metrics` telemetry displaying PostgreSQL health, Qdrant `44`-vector status, and PostgreSQL-backed monthly GAPPA INR budget progress bar (`₹X / ₹420`).

### C. Map-First Geospatial Workspace (`frontend/src/screens/GeospatialIntelligencePage.tsx`)
- **Dominant Map Canvas:** Interactive `GoaMapLibreCanvas` (`next/dynamic` with `ssr: false`) over OpenFreeMap Positron with verified Goa constituency polygons and Mandrem AC-01 highlight.
- **Analytical Layer Controls & KPI Strip:** Segmented operational layer selector, 5-card KPI + circular donut strip, and full-width searchable 48-booth table synchronized with map selection.
- **Right-Side Booth Detail Slide-Over:** Displays official booth provenance, honest `Booth Coordinates Unavailable` notice (zero fabricated pins), real operational metrics, explicit `Unavailable` historical Form 20 state, and an **"Ask GAPPA about this booth"** contextual handoff button.

### D. Interactive Intelligence Dashboard (`frontend/src/screens/IntelligenceDashboardPage.tsx`)
- Upgraded `OverviewKpiGrid.tsx` to hairline cards with inline `CircularRing` gauges.
- Upgraded `CoverageAndProgressPanel.tsx` and `IntelligenceDashboardPage.tsx` with **interactive booth cross-filtering** (clicking a booth row filters dashboard metrics and surfaces a removable filter chip), `PageHeader`, and `TableSkeleton`.

### E. Role Workspaces & Reporting
- **Researcher (`frontend/src/screens/ResearcherWorkspacePage.tsx`):** 4-KPI instrument summary, status filters, full-width questionnaire lifecycle table (`Preview`, `Edit`, `Review`, `Publish`, `Clone`), one-click Mandrem 5-question draft loader (`MANDREM-COMM-RES`), and slide-over blank draft drawer.
- **Surveyor (`frontend/src/screens/FieldWorkerHomePage.tsx`, `frontend/src/screens/VisitFormPage.tsx`):** Mobile-first 4-KPI strip, status filter pills, 4-stage assignment stepper bars, and a 4-step progress header inside the Visit 1 / Visit 2 form.
- **Reporting (`frontend/src/screens/ReportingWorkspacePage.tsx`):** Upgraded `PageHeader`, circular `KpiTile` preview cards, Booth Coverage Preview table, and real streamed 8-sheet XLSX export (`POST /api/v1/reports/export.xlsx`).
- **Coordinator, Auditor & Settings (`CoordinatorWorkspacePage.tsx`, `AuditorWorkspacePage.tsx`, `SettingsLanguagePage.tsx`):** Unified `PageHeader`, `KpiTile`, `TableSkeleton`, and SSR-hydration-safe `localStorage` initialization in `SettingsLanguagePage.tsx`.

### F. Premium GAPPA Copilot Drawer (`frontend/src/components/gappa/GappaDrawer.tsx`)
- **6 Distinct Operational States:** `Ready`, `Retrieving evidence & executing tools...`, `Answer complete`, `Provider unavailable`, `Budget limit reached`, and `Scope denied`.
- **Evidence-First Presentation:** Route-aware suggested prompts, tool-execution summary badge, structured 2-column metric cards, expandable rich citations & evidence drawer (`source_path`, `section`, `evidence_id`), validated UI action chips, explicit Devanagari Konkani toggle, `model_used` badge, copy, retry (on both error and completed turns), and feedback controls.

---

## 4. Honest Missing-Backend Boundaries (No Fabricated Data)

Where backend endpoints or source datasets do not yet exist, the UI explicitly discloses unavailability instead of inventing records or metrics:

| Capability | UI Behaviour | Source / Reason |
|---|---|---|
| Per-session listing/revocation UI | Explicitly noted in `AccountDetailDrawer.tsx`; account deactivation immediately revokes all active server sessions. | No individual session-list API beyond account deactivation (`user_sessions` revoked server-side on deactivate). |
| Automated backup telemetry | Explicitly noted in Admin System Health tab; references operator runbook and `scripts/backup-postgres.ps1`. | No automated backup scheduler telemetry endpoint in FastAPI. |
| Persistent report archive list | Explicitly noted in Reporting History tab; links to metadata-only `report.xlsx_exported` audit records. | Reports are generated deterministically and streamed on demand via `POST /api/v1/reports/export.xlsx`. |
| Polling-station GPS coordinates | Explicitly displays `Booth Coordinates Unavailable` in Geospatial Booth Detail Drawer. | Official Mandrem 48-booth directory has verified names/codes without latitude/longitude coordinates; zero coordinates fabricated. |
| Historical Mandrem Form 20 results | Explicitly displays `Unavailable` (`0` imported `BoothElectionResult` rows). | Downloaded Form 20 PDF is scanned/unextractable without OCR; zero values are never substituted. |

---

## 5. Verification Evidence & Performance Benchmarks

### A. Automated Verification Suite (`.\scripts\verify-deployment.ps1`)

| Check | Result | Measured Output |
|---|---|---|
| Secret hygiene (`.env.deploy`) | **PASS** | Present, Git-ignored, untracked; `0` secret or `VITE_` hits in `frontend/src/`. |
| Docker Compose deployment config | **PASS** | Validated cleanly (`compose.deploy.yaml`). |
| Production Docker builds (`api`, `frontend`) | **PASS** | `mapu-api:local` and `mapu-frontend:local` built non-root (`uid/gid 10001`). |
| PostgreSQL + FastAPI test suite | **PASS** | `37 passed, 0 skipped` in `21.04s`. |
| Ruff lint & format check | **PASS** | `All checks passed!`, `103 files already formatted`. |
| Alembic migration & drift check | **PASS** | `74b6831da0ed (head)`, `No new upgrade operations detected.`, `26` expected public tables. |
| Trilingual i18n parity (`validate-i18n.mjs`) | **PASS** | `en=238`, `kok=238`, `hi=238` keys (`100%` parity, `fallback_leakage=0`). |
| TypeScript & Next.js 15.5.31 production build | **PASS** | Compiled in `5.1s`; `26` App Router `page.tsx` routes (`26` static + `5` dynamic endpoints); shared JS `103 kB`. |
| Live Docker container health | **PASS** | All `5` containers `running healthy`: `mapu-postgres-dev`, `mapu-qdrant-deploy`, `mapu-api-deploy`, `mapu-frontend-deploy`, `mapu-web-deploy`. |
| Reverse proxy routing & security headers | **PASS** | Verified SPA root, `/login`, immutable `_next/static/css/*`, `/api/health`, `/api/ready`, `/api/docs=404` at `http://127.0.0.1:8088`. |

### B. Next.js Production Bundle Breakdown (Selected Primary Routes)

| Route | Route Size | First Load JS | Mode |
|---|---:|---:|---|
| Shared across all routes | — | `103 kB` | Shared |
| `/portal` | `3.59 kB` | `128 kB` | Static |
| `/login` | `1.45 kB` | `126 kB` | Static |
| `/admin` | `14.3 kB` | `152 kB` | Static |
| `/geospatial` | `8.27 kB` | `252 kB` | Static (MapLibre dynamically loaded client-side) |
| `/intelligence` | `15.7 kB` | `260 kB` | Static |
| `/researcher` | `140 B` | `143 kB` | Static |
| `/reports` | `6.2 kB` | `144 kB` | Static |
| `/surveyor` / `/field` | `142 B` | `142 kB` | Static |
| `/coordinator` | `4.76 kB` | `142 kB` | Static |
| `/auditor` | `4.16 kB` | `142 kB` | Static |
| `/settings` | `3.98 kB` | `141 kB` | Static |

### C. Measured Live Latencies on `http://127.0.0.1:8088` (Through Nginx Reverse Proxy)

Measured with authenticated synthetic admin session (`syn-acceptance-admin@mapu.synthetic.invalid`) against the live 5-container stack:

| Target | HTTP | Measured Latency | Payload / Notes |
|---|---:|---:|---|
| `GET /portal` | `200` | `48.2 ms` | `20,607 bytes` (`_next/static` verified) |
| `GET /login` | `200` | `14.9 ms` | `7,608 bytes` |
| `GET /admin` | `200` | `15.8 ms` | `8,013 bytes` |
| `GET /geospatial` | `200` | `13.4 ms` | `8,248 bytes` |
| `GET /intelligence` | `200` | `12.8 ms` | `8,441 bytes` |
| `GET /researcher` | `200` | `13.3 ms` | `8,243 bytes` |
| `GET /reports` | `200` | `13.2 ms` | `8,043 bytes` |
| `GET /surveyor` | `200` | `15.2 ms` | `8,221 bytes` |
| `GET /coordinator` | `200` | `15.0 ms` | `8,071 bytes` |
| `GET /auditor` | `200` | `12.2 ms` | `8,039 bytes` |
| `GET /settings` | `200` | `15.4 ms` | `8,003 bytes` |
| `POST /api/v1/auth/login` | `200` | `474.2 ms` | Argon2id verification + HttpOnly cookie + CSRF cookie |
| `GET /api/ready` | `200` | `143.8 ms` | PostgreSQL + Qdrant + GAPPA live readiness |
| `GET /api/v1/users?limit=100` | `200` | `45.1 ms` | Admin Accounts table source |
| `GET /api/v1/constituencies` | `200` | `21.3 ms` | Authorised constituency inventory |
| `GET /api/v1/booths` | `200` | `24.8 ms` | Verified 48 Mandrem polling stations |
| `GET /api/v1/questionnaires` | `200` | `51.4 ms` | Versioned survey instruments |
| `GET /api/v1/intelligence/overview` | `200` | `71.5 ms` | Deterministic operational aggregates |
| `GET /api/v1/intelligence/booths?limit=100` | `200` | `49.1 ms` | Per-booth coverage & progress |
| `GET /api/v1/intelligence/community-issues` | `200` | `23.3 ms` | Privacy-suppressed issue aggregates |
| `GET /api/v1/reports/preview` | `200` | `127.4 ms` | Executive report preview payload |
| `GET /api/v1/gappa/status` | `200` | `167.7 ms` | Live provider, RAG (`44` vectors), INR budget |
| `GET /api/v1/ops/metrics` | `200` | `128.4 ms` | Operational telemetry |
| `POST /api/v1/reports/export.xlsx` | `200` | `362.0 ms` | `16,972 bytes` (verified ZIP/XLSX binary stream) |

### D. Automated Browser Visual Acceptance Status

| Check | Status | Details |
|---|---|---|
| Chrome DevTools viewport screenshots (`1920×1080`, `1440×900`, `1024×768`, mobile) | **BLOCKED** | Host Chrome remote debugging is disabled (`ENOENT: C:\Users\prave\AppData\Local\Google\Chrome\User Data\DevToolsActivePort`). To run automated visual captures later, enable remote debugging in Chrome (`chrome://inspect/#remote-debugging`), or inspect the live transformed application directly at `http://127.0.0.1:8088` using synthetic admin account `syn-acceptance-admin@mapu.synthetic.invalid`. |
