# mapU — Complete Next.js 15 App Router Route Inventory

**Date:** 2026-12-21  
**Framework:** Next.js 15.5.31 App Router (`output: 'standalone'`, React 19, TypeScript 5.7)  
**Canonical Shell:** `ProtectedShell` → `Layout` (`frontend/src/components/Layout.tsx`)  
**Total App Router Endpoints:** 30 static/page routes + 5 dynamic routes + `/healthz`

---

## 1. Authenticated Application Routes

| Route | Page Component | Layout | Role Visibility | Existing Functionality & API Dependencies | State & Redesign Spec |
|---|---|---|---|---|---|
| `/command-centre` | `CommandCentrePage` | `ProtectedShell` + `Layout` | `ADMIN`, `RESEARCHER`, `AUDITOR` | Executive KPI strip, constituency registry table, actionable attention queue, workspace drill-downs, recent audit activity (`/intelligence/constituency-overview`, `/governance/data-sources`, `/governance/summary`, `/audit-events`). | **Redesigned** — default executive landing for `ADMIN`/`RESEARCHER`; zero mock KPIs. |
| `/geospatial` | `GeospatialIntelligencePage` | `ProtectedShell` + `Layout` | `ADMIN`, `RESEARCHER` | Interactive MapLibre GL JS (OpenFreeMap Positron + verified worker `/maplibre/maplibre-gl-worker.js`) + Goa AC GeoJSON (`IN-GA-AC-1` auto `fitBounds`), 3-region desktop workspace, layer pills, collapsible period filters, Official Elector Summary, Historical Aggregates, searchable 48-booth registry, right-side Booth Detail Drawer. | **Redesigned** — 3-region collapsible desktop explorer, fullscreen map toggle, Mandrem auto-bounds verified. |
| `/intelligence` | `IntelligenceDashboardPage` | `ProtectedShell` + `Layout` | `ADMIN`, `RESEARCHER` | Overview KPIs with `CircularRing`, interactive booth cross-filtering, assignment/visit progress, community issues (with `N=10` provisional suppression), evidence-backed insights, historical events (`/intelligence/*`). | **Redesigned** — unified `PageHeader`, cross-filter chips, separate constituency vs booth historical status. |
| `/data-hub` | `DataHubPage` | `ProtectedShell` + `Layout` | `ADMIN`, `RESEARCHER`, `AUDITOR` | Source Catalogue (`/governance/data-sources`), paginated searchable Booth Registry Explorer (`/intelligence/booth-registry`), Dataset Detail Drawer with lineage view, and controlled client-side validation preview stepper with honest CLI commit boundary. | **Redesigned** — first-class Data Hub with provenance & lineage drawer. |
| `/knowledge` | `PolicyKnowledgePage` | `ProtectedShell` + `Layout` | `ADMIN`, `RESEARCHER`, `COORDINATOR`, `AUDITOR` | Searchable approved metric & methodology dictionary (`/intelligence/metrics/definitions`), Qdrant `44`-vector RAG health (`/gappa/status`), honest unavailable state for unsourced manifesto/public-promise table. | **Redesigned** — distinct Policy & Knowledge workspace. |
| `/reports` | `ReportingWorkspacePage` | `ProtectedShell` + `Layout` | `ADMIN`, `RESEARCHER` | Configure, Preview (KPI rings, Booth Coverage Preview, Official Elector Summary, Historical Events), real streamed 8-sheet XLSX export (`/reports/preview`, `/reports/export.xlsx`, `/intelligence/elector-summary`), export status & honest archive note. | **Redesigned** — unified enterprise reporting workspace. |
| `/governance` | `GovernancePage` | `ProtectedShell` + `Layout` | `ADMIN`, `AUDITOR` | Overview & open items, Data Provenance, Access Governance (roles, MFA, active sessions), Policies & Approvals (`N=10` explicitly provisional/unapproved), and Audit Explorer with right-side Event Detail Drawer (`/governance/summary`, `/governance/data-sources`, `/audit-events`). | **Redesigned** — full Governance & Oversight workspace. |
| `/admin` | `AdminWorkspacePage` | `ProtectedShell` + `Layout` | `ADMIN` | 4-KPI executive summary, full-width Accounts table (debounced search, sort, column visibility, pagination), `AccountDetailDrawer`, 5-step `CreateAccountWizard`, 5-role RBAC Capability Matrix, Constituency & 48-Booth Registry, System Health & GAPPA INR budget (`/users`, `/roles`, `/scopes`, `/constituencies`, `/booths`, `/ops/metrics`). | **Redesigned** — Zoho-inspired internal workforce & RBAC command centre. |
| `/auditor` | `AuditorWorkspacePage` | `ProtectedShell` + `Layout` | `AUDITOR`, `ADMIN` | Read-only append-only audit log explorer with filters and detail inspection (`/audit-events`). | **Redesigned** — shares `PageHeader` & audit table grammar. |
| `/researcher` & `/researcher/questionnaires` | `ResearcherWorkspacePage` | `ProtectedShell` + `Layout` | `RESEARCHER`, `ADMIN` | 4-KPI overview, status filter pills, instrument lifecycle table, one-click `MANDREM-COMM-RES` 5-question draft loader, slide-over new draft drawer (`/questionnaires`). | **Redesigned** — consistent enterprise lifecycle table. |
| `/researcher/questionnaires/[id]/edit` | `QuestionnaireEditorPage` | `ProtectedShell` + `Layout` | `RESEARCHER`, `ADMIN` | Draft-only question builder supporting Visit 1 / Visit 2, single/multi-choice, cross-question `must_differ_from` validation (`/questionnaires/{id}`). | **Preserved & Styled** — immutable published versions enforced. |
| `/researcher/questionnaires/[id]/preview` | `QuestionnairePreviewPage` | `ProtectedShell` + `Layout` | `RESEARCHER`, `ADMIN` | Read-only rendered survey preview (`/questionnaires/{id}`). | **Preserved & Styled**. |
| `/coordinator` | `CoordinatorWorkspacePage` | `ProtectedShell` + `Layout` | `COORDINATOR`, `ADMIN` | Scoped household reference generation, fieldworker assignment creation/reassignment, assignment monitoring (`/references`, `/assignments`). | **Redesigned** — unified `PageHeader`, KPI strip, scoped tables. |
| `/field` & `/surveyor` | `FieldWorkerHomePage` | `ProtectedShell` + `Layout` | `FIELD_WORKER` | Mobile-first 4-KPI strip, status filter pills, 4-stage assignment stepper bars (`/me/assignments`). | **Redesigned** — mobile-first field operations workflow. |
| `/field/assignments/[assignmentId]/consent` | `ConsentScreenPage` | `ProtectedShell` + `Layout` | `FIELD_WORKER` | Mandatory voluntary consent capture / refusal gate (`/consent/active`, `/consent/record`). | **Preserved** — consent refusal never writes response rows. |
| `/field/assignments/[assignmentId]/visit/[visitNumber]` | `VisitFormPage` | `ProtectedShell` + `Layout` | `FIELD_WORKER` | 4-step progress header, Visit 1 / Visit 2 draft save, resume, and idempotent submission (`/surveys/*`). | **Redesigned** — step progress header + validation feedback. |
| `/field/submissions` & `/submissions` | `MySubmissionsPage` | `ProtectedShell` + `Layout` | `FIELD_WORKER` | Fieldworker own-submission status history (`/me/submissions`). | **Preserved & Styled**. |
| `/settings` | `SettingsLanguagePage` | `ProtectedShell` + `Layout` | All authenticated roles | Global English / Konkani / Hindi switcher, SSR-safe preference persistence, MFA enrollment controls (`/auth/mfa/*`). | **Redesigned** — hydration-safe settings workspace. |

---

## 2. Public, Auth, Boundary & Utility Routes

| Route | Component | Purpose |
|---|---|---|
| `/` | Root redirect | Redirects unauthenticated users to `/portal` and authenticated users to their role home. |
| `/portal`, `/login`, `/mfa`, `/recovery` | Auth screens | Institutional role-portal selector, Argon2id cookie + CSRF login, TOTP MFA verification, institutional recovery guidance. |
| `/cadre`, `/portal/cadre`, `/public`, `/unauthorized` | Governance boundary screens | Honest proposed-role (`CADRE`) notice, public information boundary, and RBAC denial screen. |
| `/healthz` | Route handler | Container liveness probe (`200 ok`). |

---

## 3. Audit Findings Resolved

- **Legacy aliases preserved cleanly:** `/surveyor` (alias for `/field`), `/submissions` (alias for `/field/submissions`), `/researcher` (alias for `/researcher/questionnaires`) retained for link compatibility without duplicating screen logic.
- **Zero dead controls:** Every navigation link, filter, search box, drawer, export button, and GAPPA prompt connects to live FastAPI state or discloses its honest Phase 2 backend boundary.
- **Mandrem geometry focus bug fixed:** `GoaMapLibreCanvas` automatically fits bounds to `IN-GA-AC-1` (`[73.675382, 15.622527, 73.823621, 15.730098]`) whenever `AC-01-MANDREM` is selected.
