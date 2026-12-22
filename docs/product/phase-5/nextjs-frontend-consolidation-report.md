# mapU — Unified Next.js Frontend Consolidation Report

**Date:** 2026-12-21  
**Branch:** `feature/phase-2a-foundation`  
**Canonical Frontend:** `D:\mapU\frontend` (Next.js 15.5.31 App Router + React 19 + TypeScript + Tailwind CSS 3 + MapLibre GL 6.23)  
**Backend:** Existing Python FastAPI (`apps/api`) + PostgreSQL 17 + Qdrant

---

## 1. Repository Discovery & Existing Next.js Inspection

- Searched `D:\mapU` (excluding `node_modules`, `.venv`, `.git`) for `next.config.*`, `app/layout.tsx`, `app/page.tsx`, and `"next"` dependencies across all `package.json` files.
- **Finding:** No pre-existing Next.js project or standalone Next.js form existed anywhere in the repository (`package.json` existed only at root, `backend/` legacy Express prototype, and `frontend/` React 19 + Vite 6 application).
- All existing field survey forms (`ConsentScreenPage.tsx`, `VisitFormPage.tsx`), questionnaire authoring (`QuestionnaireEditorPage.tsx`, `QuestionnairePreviewPage.tsx`), and all 23 Stitch screen integrations already lived in `frontend/src/` and were migrated directly into the canonical Next.js App Router application.

## 2. Canonical Directory & Stitch Design Reference Relocation

- **Canonical frontend:** `D:\mapU\frontend` (single active Next.js App Router project; zero nested apps).
- **Stitch reference relocated:** `D:\mapU\frontend\frontendmapU\stitch_mapu_election_analytics_workspace` → `D:\mapU\design-reference\stitch_mapu_election_analytics_workspace` (destination did not previously exist; empty `frontend/frontendmapU` removed).
- Excluded `design-reference`, `frontend/.next`, and `frontend/out` from `.dockerignore` and `.gitignore`.

## 3. Next.js App Router Architecture

- **Config:** `frontend/next.config.ts` with `output: 'standalone'`, `outputFileTracingRoot: __dirname`, `poweredByHeader: false`, `images: { unoptimized: true }`, and dev-only `/api/:path*` proxy rewrites to `http://127.0.0.1:8010`.
- **Root Layout & Shared Providers:** `frontend/src/app/layout.tsx` (Server Component) wraps a single client provider tree `frontend/src/app/providers.tsx` (`LocaleProvider` → `AuthProvider` → `GappaProvider`).
- **Hydration Safety:** `LocaleProvider` initializes to `'en'` during SSR and syncs persisted `localStorage` locale in `useEffect`; `api/client.ts` uses `process.env.NEXT_PUBLIC_API_URL || '/api/v1'` and guards `document.cookie` when `typeof document === 'undefined'`.
- **Pages Router Conflict Prevention:** Moved `frontend/src/pages/` → `frontend/src/screens/` so Next.js treats `frontend/src/app/` as the sole App Router tree.

## 4. Complete Route Map (26 Static + 5 Dynamic Routes)

| Group | Routes | Access |
|---|---|---|
| Entry & Public | `/`, `/portal`, `/public`, `/cadre`, `/portal/cadre`, `/healthz`, `/_not-found` | Public (Cadre clearly marked Proposed / Access Pending) |
| Authentication | `/login`, `/mfa`, `/recovery`, `/unauthorized` | Cookie + CSRF + TOTP MFA; honest admin-managed recovery |
| Admin | `/admin` | `ADMIN` |
| Researcher | `/researcher`, `/researcher/questionnaires`, `/researcher/questionnaires/[id]/edit`, `/researcher/questionnaires/[id]/preview` | `RESEARCHER`, `ADMIN` |
| Intelligence & Reports | `/intelligence`, `/geospatial`, `/reports` | `ADMIN`, `RESEARCHER` |
| Coordinator | `/coordinator` | `COORDINATOR`, `ADMIN` |
| Field Worker / Surveyor | `/surveyor`, `/field`, `/field/assignments/[assignmentId]/consent`, `/field/assignments/[assignmentId]/visit/[visitNumber]`, `/submissions`, `/field/submissions` | `FIELD_WORKER` |
| Auditor & Settings | `/auditor`, `/settings` | `AUDITOR`/`ADMIN`; all authenticated roles for `/settings` |

## 5. Authentication & RBAC Preservation

- Preserved existing FastAPI HttpOnly session cookies, double-submit `X-CSRF-Token`, TOTP MFA (`/api/v1/auth/mfa`), and server-enforced 5-role + geographic scope RBAC.
- Shared `ProtectedShell.tsx` enforces unauthenticated redirect → `/login`, pending MFA redirect → `/mfa`, and role mismatch → `UnauthorizedPage` inside `Layout.tsx`. No second auth library introduced.

## 6. Global Multilingual System (English, Konkani, Hindi)

- Single shared `LocaleProvider` (`en`, `kok`, `hi`) persisted across routes.
- Validated via `node frontend/scripts/validate-i18n.mjs`: **190 keys across `en`, `kok`, and `hi` (100% parity, `fallback_leakage=0`)**.

## 7. Geospatial MapLibre GL SSR Compatibility

- `GoaMapLibreCanvas` (`maplibre-gl@^6.23.0`, OpenFreeMap Positron, verified 40-AC Goa GeoJSON at `/geodata/goa_assembly_constituencies.geojson`) is marked `'use client'` and loaded dynamically via `next/dynamic(..., { ssr: false })` inside `GeospatialIntelligencePage.tsx`.
- Zero SSR crashes; zero fabricated booth coordinates.

## 8. GAPPA Copilot Integration

- `GappaContext` and `GappaDrawer` migrated to `next/navigation` (`usePathname`, `useRouter`) and mounted globally in `Layout.tsx` for `ADMIN` and `RESEARCHER`.
- Truthfully reflects live backend `/api/v1/gappa/status` readiness without fabricating AI outputs.

## 9. Authoritative Branding

- Retained byte-identical official `/logo.png` (`4,382,019` bytes, `SHA-256: 24F1ECC14AC63B23BC29C1844EE3A766FF6F09A425949F0FC0451D29CB439BD7`) and institutional navy/gold Stitch palette.

## 10. Deployment Architecture (Next.js Standalone + Nginx + FastAPI)

- `frontend/Dockerfile`: Multi-stage Node 24 Alpine standalone Next.js container, non-root UID `10001`, `STOPSIGNAL SIGTERM`, `HEALTHCHECK` on `http://127.0.0.1:3000/healthz`, zero secrets copied.
- `compose.deploy.yaml`: Internal `frontend` (`mapu-frontend-deploy`, port `3000`, no public host port) + `web` (`nginxinc/nginx-unprivileged:1.27-alpine`, `mapu-web-deploy`, `127.0.0.1:8088:8080`) + `api` (`mapu-api-deploy`) + `postgres` (`mapu-postgres-dev`) + optional `qdrant` (`mapu-qdrant-deploy`).
- `deploy/nginx/default.conf`: Routes `/api/*` → `api:8000`, `/_next/static/*` → `frontend:3000` (immutable cache), `/*` → `frontend:3000` with strict security headers and MapLibre-compatible CSP (`tiles.openfreemap.org`, `worker-src 'self' blob:`).
- Updated `.github/workflows/ci.yml` and `scripts/verify-deployment.ps1`.

## 11. Vite Runtime Retirement

- Removed only after clean Next.js build succeeded: `frontend/vite.config.ts`, `frontend/index.html`, `frontend/src/main.tsx`, `frontend/src/App.tsx`, `frontend/src/vite-env.d.ts`, `frontend/src/index.css`, `frontend/dist/`.
- Uninstalled `vite`, `@vitejs/plugin-react`, and `react-router-dom` (48 packages removed cleanly from `package.json` and `package-lock.json`).

## 12. Verification Evidence

- `node frontend/scripts/validate-i18n.mjs`: **PASS** (`en=200, kok=200, hi=200`, `fallback_leakage=0`).
- `npm --prefix frontend run build` (`next build`): **PASS** (`26/26` static routes + `5` dynamic routes, `frontend/.next/standalone/server.js` generated).
- `npm --prefix frontend run typecheck` (`tsc --noEmit`): **PASS** (zero errors).
- Live Docker deployment stack (`http://127.0.0.1:8088` via `compose.deploy.yaml` + Nginx): **PASS**
  - All 5 containers `running healthy`: `mapu-postgres-dev`, `mapu-qdrant-deploy`, `mapu-api-deploy`, `mapu-frontend-deploy`, `mapu-web-deploy`.
  - Verified live HTTP 200 Next.js routes (`/`, `/portal`, `/login`, `/mfa`, `/recovery`, `/public`, `/cadre`, `/intelligence`, `/researcher`, `/geospatial`, `/reports`), immutable `/_next/static/*` caching, strict security headers, `/api/docs=404`, cookie+CSRF auth, Mandrem `AC-01-MANDREM` (`48` booths + `MANDREM-COMM-RES` v1 draft), and live GAPPA English & Devanagari Konkani queries against Qdrant (`44` vectors) + Sarvam `glm5.3-flash`.
- **Automated Browser UI Acceptance (`http://127.0.0.1:8088`):** **BLOCKED** — Chrome DevTools connection failed with `ENOENT: C:\Users\prave\AppData\Local\Google\Chrome\User Data\DevToolsActivePort` (remote debugging not active on host Chrome). Not claimed as passed.
- `.\scripts\verify-api.ps1` & `.\scripts\verify-deployment.ps1`: **PASS** (`37 passed, 0 skipped`, Ruff clean, Alembic `74b6831da0ed (head)`, 26 public tables).

## 13. Next Operational Step

- Run interactive human browser walkthrough on `http://127.0.0.1:8088` if host Chrome DevTools remote debugging remains unavailable, and obtain Privacy Owner sign-off on suppression thresholds before any controlled pilot.
