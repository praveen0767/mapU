# mapU — Frontend–Backend Contract Matrix (Stitch Integration)

**Date:** 2026-12-20  
**Scope:** Mapping all 23 Google Stitch design screens (`frontend/frontendmapU/stitch_mapu_election_analytics_workspace/`) to existing FastAPI endpoints, roles, scopes, and explicit unavailable states.

## 1. Screen-to-Route & API Contract Matrix

| # | Stitch Screen | React Route / Component | Backend Endpoints (Existing) | Auth / Roles / Scope | Missing / Unavailable Contracts |
|---|---|---|---|---|---|
| 1 | `auth_portal_selection` | `/portal` (`PortalSelectionPage.tsx`) | `GET /api/v1/auth/session` (redirect if signed in) | Public entry; portal choice is UI hint only | None |
| 2 | `auth_admin_login` | `/login?portal=admin` (`LoginPage.tsx`) | `POST /api/v1/auth/login`, `POST /api/v1/auth/mfa`, `GET /api/v1/auth/session` | Public → Cookie + CSRF → Backend `ADMIN` role | None |
| 3 | `auth_researcher_login` | `/login?portal=researcher` (`LoginPage.tsx`) | Same as above | Public → Backend `RESEARCHER` role | None |
| 4 | `auth_surveyor_login` | `/login?portal=surveyor` (`LoginPage.tsx`) | Same as above | Public → Backend `FIELD_WORKER` role | None |
| 5 | `auth_coordinator_auditor_access` | `/login?portal=coordinator\|auditor` (`LoginPage.tsx`) | Same as above | Public → Backend `COORDINATOR` / `AUDITOR` role | None |
| 6 | `auth_mfa_password_recovery` | `/login` MFA step + recovery panel (`LoginPage.tsx`) | `POST /api/v1/auth/mfa`, `POST /api/v1/auth/change-password` | MFA pending session / Authenticated | Email password-reset delivery **Unavailable** (no SMTP/email provider; Admin-assisted reset required) |
| 7 | `auth_security_rbac_states` | `/unauthorized` (`UnauthorizedPage.tsx`) + `LoginPage.tsx` error banners | Real `401`/`403`/`429` error responses from FastAPI | Any | None |
| 8 | `auth_cadre_login` | `/portal/cadre` (`CadreProposedPage.tsx`) | None (strictly proposed; no backend role) | Public informational only | `CADRE` RBAC role **Not Implemented / Proposed** |
| 9 | `role_04_cadre_workspace_proposed` | `/portal/cadre` (`CadreProposedPage.tsx`) | None | Public informational only | `CADRE` workspace & APIs **Pending Governance Approval** |
| 10 | `auth_common_people_access` | `/public` (`CommonPeoplePage.tsx`) | None (isolated from internal staff APIs) | Public informational only | Public voluntary civic feedback endpoint **Unavailable / Pending Approval** (no public write endpoint; constituency corrected to verified **AC-01**) |
| 11 | `role_01_admin_workspace` | `/admin` (`AdminWorkspacePage.tsx`) | `GET/POST /api/v1/users`, `POST /users/{id}/activate\|deactivate`, `GET/POST/DELETE /users/{id}/roles\|scopes`, `GET/POST /constituencies`, `GET/POST /booths`, `GET /api/v1/audit-events`, `GET /api/v1/ops/metrics`, `GET /api/ready` | Auth + `ADMIN` | None |
| 12 | `role_02_researcher_workspace` | `/researcher/questionnaires` (+ `/edit`, `/preview`) (`ResearcherWorkspacePage.tsx`) | `GET/POST /api/v1/questionnaires`, `GET/PUT /questionnaires/{id}`, `POST /questionnaires/{id}/validate\|submit-review\|publish` | Auth + `RESEARCHER` / `ADMIN` | None |
| 13 | `role_03_surveyor_field_workspace` | `/field`, `/field/assignments/:id/consent`, `/field/assignments/:id/visit/:n`, `/field/submissions` | `GET /api/v1/me/assignments`, `GET /consent/active`, `POST /consent/record`, `POST /visits/start`, `GET /visits/{id}`, `PUT /visits/{id}/draft`, `POST /visits/{id}/submit`, `GET /me/submissions` | Auth + `FIELD_WORKER` + assigned scope | None |
| 14 | `role_06_coordinator_workspace` | `/coordinator` (`CoordinatorWorkspacePage.tsx`) | `GET /booths`, `GET/POST /references`, `GET/POST /assignments`, `POST /assignments/{id}/reassign`, `GET /assignments/field-workers` | Auth + `COORDINATOR` / `ADMIN` + booth scope | Flagged submission review queue **Unavailable** (not in Phase 3/4 schema) |
| 15 | `role_07_auditor_read_only_workspace` | `/auditor` (`AuditorWorkspacePage.tsx`) | `GET /api/v1/audit-events`, `GET /api/v1/submissions`, `GET /api/v1/ops/metrics` | Auth + `AUDITOR` / `ADMIN` (strictly read-only) | None |
| 16 | `intelligence_overview` | `/intelligence` (`IntelligenceDashboardPage.tsx`) | `GET /api/v1/intelligence/overview`, `/coverage`, `/community-issues`, `/insights`, `/historical-context`, `/metrics/definitions` | Auth + `ADMIN` / `RESEARCHER` + geo scope | Mandrem 2022 Form 20 booth results **Unavailable** (scanned PDF) |
| 17 | `geospatial_intelligence` | `/geospatial` (`GeospatialIntelligencePage.tsx`) | `GET /api/v1/constituencies`, `/booths`, `/intelligence/booths`, `/intelligence/overview`, `/intelligence/historical-context` | Auth + `ADMIN` / `RESEARCHER` + geo scope | Booth GPS coordinates & GeoJSON boundaries **Unavailable** (not in schema; no fabricated map pins) |
| 18 | `reporting_overview` | `/reports` (`ReportingWorkspacePage.tsx`, Overview/Configure tab) | `GET /constituencies`, `/booths`, `/questionnaires`, `/reports/drive-status` | Auth + `ADMIN` / `RESEARCHER` + geo scope | Google Drive sync **Pending Configuration** |
| 19 | `report_configuration` | `/reports` (`ReportingWorkspacePage.tsx`, Configure panel) | Same as above | Same as above | Same as above |
| 20 | `report_preview` | `/reports` (`ReportingWorkspacePage.tsx`, Preview tab) | `GET /api/v1/reports/preview` | Auth + `ADMIN` / `RESEARCHER` + geo scope | None |
| 21 | `export_results` | `/reports` (`ReportingWorkspacePage.tsx`, Export Results tab) | `POST /api/v1/reports/export.xlsx` (CSRF protected) | Auth + `ADMIN` / `RESEARCHER` + geo scope | None |
| 22 | `report_history` | `/reports` (`ReportingWorkspacePage.tsx`, Report History tab) | None (persistent archive intentionally omitted per Phase 4C spec) | Auth + `ADMIN` / `RESEARCHER` | Persistent Report History **Unavailable** (audit metadata visible in `/auditor`) |
| 23 | `settings_language` | `/settings` (`SettingsLanguagePage.tsx`) | `GET /api/ready`, `GET /api/v1/gappa/status` + client `LocaleProvider` (`localStorage`) | Authenticated (any approved role) | Server-side user-preferences persistence **Unavailable** (controlled `localStorage` fallback) |

## 2. Security & Auth Client Guarantees
- All API calls use existing `frontend/src/api/client.ts` (`credentials: 'include'`, `X-CSRF-Token` double-submit header on mutating methods, same-origin `/api/v1` base URL, `apiDownloadFile` preserving server-generated XLSX filenames).
- Zero credentials or tokens stored in `localStorage`.
- Zero paid AI provider keys required (`GET /api/v1/gappa/status` honestly reports `llm_provider_configured`, `qdrant_reachable`, `rag_operational`, and `rag_status`).
