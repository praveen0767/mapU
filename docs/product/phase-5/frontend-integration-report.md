# mapU — Master Frontend Integration Report (Google Stitch → React + FastAPI)

**Date:** 2026-12-20  
**Branch:** `feature/phase-2a-foundation`  
**Stitch Source:** `frontend/frontendmapU/stitch_mapu_election_analytics_workspace/` (`mapu_design_system.md` + 23 screen exports)  
**Authoritative Logo:** `D:\mapU\logo.png` (SHA-256 `24F1ECC14AC63B23BC29C1844EE3A766FF6F09A425949F0FC0451D29CB439BD7`, verified identical to `frontend/public/logo.png`).

---

## 1. Integration Summary

All 23 Stitch screens have been converted into cohesive, reusable React + TypeScript views integrated into the single existing mapU application shell (`Layout.tsx`), backed exclusively by real FastAPI endpoints with cookie + CSRF + MFA authentication, zero Tailwind CDN scripts, zero Googleusercontent dependencies, zero fake API responses, and zero paid AI keys activated.

| Area | Status | Implemented Routes / Components & Real Backend Connections |
|---|---|---|
| Global Institutional Shell (`Layout.tsx`) | **PASS** | Deep-navy `#061637` rail, official `/logo.png`, active workspace breadcrumb, live geographic scope pill, synthetic-dev banner, persistent `English / कोंकणी / हिन्दी` selector, persistent GAPPA toggle, and permission-filtered navigation (`ADMIN`, `RESEARCHER`, `COORDINATOR`, `FIELD_WORKER`, `AUDITOR`). |
| Multi-Portal Auth & Entry (9 Stitch screens) | **PASS** | `/portal` (`PortalSelectionPage.tsx`), `/login?portal=...` (`LoginPage.tsx` with password visibility toggle, MFA TOTP step, honest Admin-assisted recovery notice, `401`/`403`/`429` error handling), `/unauthorized` (`UnauthorizedPage.tsx`), `/portal/cadre` (`CadreProposedPage.tsx` — proposed/pending approval, zero fake login), `/public` (`CommonPeoplePage.tsx` — isolated public info corrected to verified **Mandrem AC-01**, civic feedback honestly marked unavailable). |
| Five Role Workspaces | **PASS** | `/admin` (`AdminWorkspacePage.tsx` + new **System Health & Ops** tab wired to `/api/ready` & `/api/v1/ops/metrics`), `/researcher/questionnaires` (`ResearcherWorkspacePage.tsx` + Intelligence/Geospatial/Reports links), `/coordinator` (`CoordinatorWorkspacePage.tsx`), `/field` + `/field/submissions` + consent/visit workflows, `/auditor` (`AuditorWorkspacePage.tsx` strictly read-only + `/api/v1/ops/metrics`). |
| Intelligence & Geospatial (2 Stitch screens) | **PASS** | `/intelligence` (`IntelligenceDashboardPage.tsx`) and `/geospatial` (`GeospatialIntelligencePage.tsx` wired to `/api/v1/constituencies`, `/booths`, `/intelligence/booths`, `/intelligence/historical-context` with layer switcher, booth inspector synced to `GappaContext`, and honest **Map Geometry & Coordinates Unavailable** banner — zero fabricated map markers). |
| Reporting & Excel Export (5 Stitch screens) | **PASS** | `/reports` (`ReportingWorkspacePage.tsx`) unified 4-tab Stitch workflow: **Configure & Overview** (`/reports/drive-status`), **Report Preview** (`/reports/preview`), **Export Results** (`POST /reports/export.xlsx` preserving server filename & bytes), and **Report History** (honestly marked **Unavailable** — zero static fake rows). |
| Settings & Language (`settings_language`) | **PASS** | `/settings` (`SettingsLanguagePage.tsx`) connected to global `LocaleProvider` (`en`, `kok`, `hi`), browser-local display/accessibility toggles, and live `/api/ready` + `/api/v1/gappa/status` diagnostics. |
| GAPPA Truthful Status UI | **PASS** | `GappaDrawer.tsx` consumes real `GET /api/v1/gappa/status` displaying distinct **LLM Provider**, **Qdrant**, and **RAG** badges (`Not Configured` / `Healthy` / `Degraded` / `Operational`), zero fabricated AI answers, no paid API keys required, and map actions routed to `/geospatial`. |
| Global Multilingual Parity (`en` / `kok` / `hi`) | **PASS** | Expanded dictionaries from `86` to **`181` keys** across `en.ts`, `kok.ts`, and `hi.ts` (`100%` parity, `fallback_leakage=0`, enforced by `frontend/scripts/validate-i18n.mjs` with minimum floor `150`). `Inter`, `Noto Sans Devanagari`, and `JetBrains Mono` loaded via `index.html` and `tailwind.config.js`. |
| Production Frontend Build | **PASS** | Verified via `npm --prefix frontend run build` (`tsc -b && vite build`, exit code `0`). |
| Live Local Stack (`verify-deployment.ps1`) & Browser Check | **BLOCKED** | Docker Desktop Linux engine (`//./pipe/dockerDesktopLinuxEngine`) and Chrome DevTools (`DevToolsActivePort`) are unavailable on host in this session; backend unit tests (`12 passed`) and Ruff (`100 files formatted`) passed locally. |

## 2. Explicit Unavailable / Missing Backend Contracts
Full details in [frontend-backend-contract-matrix.md](file:///d:/mapU/docs/product/phase-5/frontend-backend-contract-matrix.md):
- **Automated Password Reset Email:** Unavailable (no SMTP delivery; Admin-assisted recovery documented).
- **Cadre RBAC Role & Workspace:** Proposed only; pending formal governance & backend RBAC approval.
- **Common People Civic Feedback Submission:** Unavailable; isolated public info page only.
- **Polling-Station GPS Coordinates & Polygon Geometry:** Unavailable in approved schema; verified booth metadata & telemetry grid shown without fake pins.
- **Persistent Report File Archive (Report History):** Intentionally unavailable per Phase 4C privacy rules; export metadata audited in `/auditor`.
- **Server-Side User Preferences API:** Unavailable; controlled `localStorage` fallback used.
- **Live Paid AI Provider (`SARVAM_API_KEY`) & Live Qdrant Vectors:** Intentionally not activated in this phase.
