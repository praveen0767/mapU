# mapU — Product Recovery Sprint Report

**Date:** 2026-12-21  
**Branch:** `feature/phase-2a-foundation`  
**Gateway:** `http://127.0.0.1:8088` (Nginx → Next.js 15 Standalone + FastAPI + PostgreSQL 17 + Qdrant `v1.13.1`)

---

## Recovery Checklist & Honest Status

| Item | Status | Verification Evidence |
|---|---|---|
| **Task 1 — GAPPA End-to-End Repair** | **PASS** | Fixed `classify_tools` + `get_booth_coverage` per-booth breakdown (`tools.py`, `orchestrator.py`), added Romanised Konkani keyword routing, added 45s `AbortController` timeout + network error handling (`client.ts`), added explicit Devanagari Konkani toggle, `model_used` badge, fresh status fetch on open, and Retry on error bubbles (`GappaDrawer.tsx`). Executed all **8 live authenticated queries** via `http://127.0.0.1:8088/api/v1/gappa/chat`: (1) operational coverage, (2) lowest-completion booths, (3) assignment vs survey comparison, (4) community issues, (5) methodology + 4 Qdrant citations, (6) historical context in English, (7) Devanagari Konkani (`HAS_DEVANAGARI=True`), (8) Romanised Konkani input (`get_operational_overview`, `get_assignment_progress`). PostgreSQL `ai_monthly_usage` settled `₹6.229296` pre-tax (`reserved=0.000000`). |
| **Task 2 — Geospatial Primary Dashboard** | **PASS** | Updated `getDefaultRouteForRoles` (`LoginPage.tsx`) and primary sidebar order (`Layout.tsx`) so `ADMIN` and `RESEARCHER` land directly on `/geospatial`. Added KPI summary strip, Recharts circular donut (`booth_active_coverage`), searchable 48-booth directory (`code` + `display_name`), synchronized constituency/map selection, and explicit `Unavailable` / `Suppressed` states with zero fabricated booth coordinates. |
| **Task 3 — Enterprise UI Refinement** | **PASS** | Preserved mapU navy/gold Stitch design system and authoritative `/logo.png`, refined KPI cards, donut analytics, searchable booth grid, GAPPA drawer utility/error states, and responsive mobile/desktop navigation. |
| **Task 4 — Multilingual Completion** | **PASS** | Verified `en=204`, `kok=204`, `hi=204` keys (`100%` parity, `fallback_leakage=0`) via `validate-i18n.mjs`. `LocaleProvider` preserves route, filters, selected booth, and open GAPPA conversation across language switches, with explicit Devanagari Konkani toggle in `GappaDrawer`. |
| **Task 5 — Mandrem 48-Booth Data Integrity** | **PASS** | Reconciled `data/reference/mandrem/processed/mandrem_booth_registry.json` (`48` booths) against PostgreSQL `AC-01-MANDREM` (`AC01-001`..`AC01-048`, `0` name/code mismatches) and `data/reference/mandrem/manifests/sources.json`. Polling-station directory, aggregate turnout, historical Form 20 (`0` imported `BoothElectionResult` rows, `Unavailable` shown), and excluded individual electoral rolls remain strictly separated. |
| **Task 6 — Final Automated Verification** | **PASS** | `.\scripts\verify-deployment.ps1` passed: `37` PostgreSQL/API tests (`0` skipped), Ruff lint/format clean (`103` files), Alembic `74b6831da0ed (head)`, 26 public tables, `en=204/kok=204/hi=204` i18n, Next.js 15 production build + standalone container, all 5 Docker containers `running healthy`, reverse proxy routing & security headers verified at `http://127.0.0.1:8088`. |
| **Task 6 — Automated Chrome DevTools Browser Walk** | **BLOCKED** | Host Chrome remote debugging is not enabled (`ENOENT: C:\Users\prave\AppData\Local\Google\Chrome\User Data\DevToolsActivePort`). Not claimed as passed; manual interactive verification at `http://127.0.0.1:8088` is available immediately using `syn-acceptance-admin@mapu.synthetic.invalid`. |
