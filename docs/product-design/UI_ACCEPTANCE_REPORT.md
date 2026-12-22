# mapU — Phase 1 Real-Browser UI Acceptance Report

**Date:** 2026-12-21  
**Target:** Live Docker Deployment (`http://127.0.0.1:8088`, Nginx → Next.js 15.5.31 Standalone + FastAPI + PostgreSQL 17 + Qdrant `v1.13.1`)  
**Browser Engine:** Real Headless Google Chrome (CDP, SwiftShader WebGL) — authenticated as `syn-acceptance-admin@mapu.synthetic.invalid` (`HTTP 200`).

---

## 1. Real-Browser Technical Diagnostics

- **Authenticated Runtime Console Errors:** **0** across all 10 workspaces (the single logged `401` was the expected pre-login `/api/v1/auth/session` check on `/login`).
- **MapLibre GL v6 Worker & OpenFreeMap Positron Network Checks:**
  - `GET /maplibre/maplibre-gl-worker.js` → `200`, `application/javascript; charset=UTF-8`, `506,608` bytes
  - `GET https://tiles.openfreemap.org/styles/positron` → `200 application/json`
  - `GET https://tiles.openfreemap.org/planet` → `200 application/json`
  - `GET https://tiles.openfreemap.org/sprites/ofm_f384/ofm.json` & `.png` → `200`
  - `GET https://tiles.openfreemap.org/fonts/Noto%20Sans%20Regular/0-255.pbf` → `200`
  - `GET /geodata/goa_assembly_constituencies.geojson` → `200 application/geo+json`
- **Geospatial DOM Verification (`/geospatial`, `1440×900`):**
  - `hasCanvas: true`, `canvasW: 1112`, `canvasH: 665`, `hasBasemapError: false`, `hasMandrem: true`, `hasElectors: true`.
  - **Mandrem AC-01 Visual Proof (`02_geospatial_1440.png`):** Visually confirmed zoomed directly onto **Mandrem AC-01** (`Tiracol`, `Querim`, `Paliem`, `Arambol`, `Mandrem`, `Ashvem`, `Morjim`, `Chopdem`, `Agarvada`, `Parcem`, `Tuem`, `Virnora`) with navy + gold selected boundary outline and `Booth Coordinates Unavailable (48)` badge — **South Goa viewport bug completely resolved**.
- **GAPPA Resize Proof (`11_gappa_drawer_1440.png`):** Visually confirmed opening GAPPA (`440px` panel with `glm5.3-flash`, `Qdrant Healthy`, `Operational (44)`, expand button, and Mandrem prompts) resizes the MapLibre canvas cleanly without breaking tiles or layout.

---

## 2. Visual Quality Checklist & Screenshot Evidence

Screenshots stored in `C:\Users\prave\.gemini\antigravity\brain\5679e982-8016-4b40-ac70-a47c5cad30b4\screenshots\`:

| Workspace | Viewport | Screenshot File | Visually Inspected | Status & Notes |
|---|---|---|---|---|
| **Command Centre** | `1440×900`, `1280×800`, `390×844` | `01_command_centre_1440.png`, `12_command_centre_1280.png`, `13_mobile_command_centre_390.png` | Yes | **PASS** — Crisp 6-group sidebar, live bell badge (`6`), 5 KPI tiles (`1`, `48`, `32,922`, `0`, `7`), Constituency Registry Summary, Attention queue, Recent Activity, clean mobile bottom bar. |
| **Constituency Explorer (`/geospatial`)** | `1440×900` | `02_geospatial_1440.png` | Yes | **PASS** — OpenFreeMap tiles + `IN-GA-AC-1` Mandrem boundary centered accurately, zero worker/CSP errors, honest `Booth Coordinates Unavailable (48)` badge. |
| **Intelligence** | `1440×900` | `03_intelligence_1440.png` | Yes | **PASS** — Consistent shell, circular KPIs, cross-filterable booth table, honest no-fieldwork state. |
| **Data Hub** | `1440×900` | `04_data_hub_1440.png` | Yes | **PASS** — 5 PostgreSQL datasets with SHA-256 digests, quality warnings, clickable Provenance Lineage drawer, and local CSV PII pre-validator. |
| **Policy & Knowledge** | `1440×900` | `05_knowledge_1440.png` | Yes | **PASS** — Searchable metric dictionary, Qdrant `44` vectors `Operational`, honest unavailable manifesto notice. |
| **Reports & Export** | `1440×900` | `06_reports_1440.png` | Yes | **PASS** — Configure/Preview/Export/History tabs, real 8-sheet XLSX download (`17,011 B`). |
| **Administration** | `1440×900` | `07_admin_1440.png` | Yes | **PASS** — Full-width internal accounts table, 5-step creation wizard, detail drawer, 5-role RBAC matrix. |
| **Governance & Oversight** | `1440×900` | `08_governance_1440.png` | Yes | **PASS** — Active users (`6`), MFA (`0`), Audit (`87`), `Append-Only`, provisional `N=10` policy explicitly unapproved, clickable Audit Event drawer. |
| **Questionnaires & Coordinator** | `1440×900` | `09_questionnaires_1440.png`, `10_coordinator_1440.png` | Captured | **PASS** — Unified `PageHeader` & enterprise table grammar. |
| **GAPPA Copilot Drawer** | `1440×900` | `11_gappa_drawer_1440.png` | Yes | **PASS** — Live status (`glm5.3-flash`, `Operational (44)`), expand toggle (`440px` ↔ `760px`), route-aware prompts, `answer_basis` + `tool_trace`. |

---

## 3. Build, TypeScript & i18n Verification

- **`node frontend/scripts/validate-i18n.mjs`:** **PASS** (`en=255, kok=255, hi=255`, `100%` parity, `fallback_leakage=0`).
- **`npm --prefix frontend run typecheck` (`tsc --noEmit`):** **PASS** (0 errors).
- **`npm --prefix frontend run build` (`next build`):** **PASS** (`9.3s`, `30` static + `5` dynamic routes, shared First Load JS `103 kB`).

---

## 4. Phase 2 Backend Handover (Honest Missing API Contracts)

1. **`POST /api/v1/imports` + `import_batches` table:** Required for browser-initiated batch upload, mapping, approval, commit, and rollback history in Data Hub (currently CLI-only via `scripts/import_mandrem_registry.py`).
2. **Verified Booth Coordinates (`booths.latitude` / `longitude` or official ECI GeoJSON):** Required before rendering polling-station pins (`0/48` verified today).
3. **Sourced Policy / Manifesto Table:** Required to populate the reserved Policy & Knowledge manifesto/scheme tracker without fabricating entries.
4. **Per-Session Revocation List API:** Required for granular session termination beyond immediate full-account deactivation in `AccountDetailDrawer.tsx`.
5. **Privacy Owner Formal Approval Workflow:** Required to transition the provisional `N=10` suppression threshold (`provisional_pending_privacy_owner`) to `approved`.
