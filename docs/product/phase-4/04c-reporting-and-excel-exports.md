# Phase 4C — Evidence-Based Reporting & Excel Export Engine

**Date:** 2026-12-20  
**Scope:** Reporting & XLSX export functionality + local infrastructure port alignment (`5433` PostgreSQL, `8010` FastAPI). Local development, synthetic data only.

## 1. Verification Status Summary

| Area | Status | Evidence |
|---|---|---|
| PostgreSQL Host Port Migration (`5432` → `5433`) | **PASS** | `compose.yaml` & `.env.docker` updated to `127.0.0.1:5433:5432`; `mapu-postgres-dev` running healthy; persistent volume `mapu_mapu_postgres_dev` preserved; `pg_isready` accepting connections. |
| Backend Verification (`.\scripts\verify-api.ps1`) | **PASS** | Exit code `0`: **21 passed, 0 failed, 0 skipped**; `ruff check apps/api` & `ruff format --check apps/api` passed (80 files); Alembic `fb76b978dcd0 (head)` with no model drift; all 25 expected tables present. |
| Frontend Production Build | **PASS** | `npm --prefix frontend run build` (`tsc -b && vite build`) exited with code `0` (`✓ 2039 modules transformed`). |
| Live Authenticated API Preview & XLSX Export | **PASS** | `GET /api/v1/reports/preview` & `POST /api/v1/reports/export.xlsx` against `http://127.0.0.1:8010` returned `200`, `Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`, `Content-Disposition: attachment; filename="mapu-report-syn-pilot-01-20261220.xlsx"`, `15,167` bytes. |
| XLSX Workbook Inspection (`openpyxl`) | **PASS** | `load_workbook` verified all 8 sheets (`Executive Summary`, `Booth Coverage`, `Assignment Progress`, `Survey Completion`, `Community Issues`, `Evidence & Insights`, `Historical Context`, `Data Dictionary & Sources`), `Historical Context!B4 == "Unavailable"`, formula-injection sanitization, zero-denominator handling, and zero household reference codes. |
| Google Drive Integration | **PENDING** | `GET /api/v1/reports/drive-status` returns `configured: false, status: "pending_configuration"`. Local XLSX download works independently. |
| Browser UI Acceptance (`http://localhost:5173/reports`) | **BLOCKED** | Chrome DevTools MCP could not connect (`DevToolsActivePort` ENOENT — Chrome remote debugging not enabled on host). |

## 2. Backend Reporting Module & API Contracts

- **Library:** `openpyxl>=3.1.5,<4` pinned in `apps/api/pyproject.toml`.
- **Module (`apps/api/src/mapu_api/modules/reports/`):** `schemas.py`, `service.py`, `xlsx_generator.py`, `router.py`.
- **Endpoints (Auth + `geography:read` + `ADMIN`/`RESEARCHER` + geographic scope enforced):**
  - `GET /api/v1/reports/drive-status`
  - `GET /api/v1/reports/preview` (records `report.previewed` audit event)
  - `POST /api/v1/reports/export.xlsx` (CSRF-protected; records `report.xlsx_exported` metadata-only audit event)

## 3. Privacy & Security Safeguards

- Formula-injection protection (`sanitize_excel_cell`) prefixes `'` on leading `=`, `+`, `-`, `@`, `\t`, `\r`.
- Inherits provisional `N=10` minimum-cell, complementary, and differencing suppression from Phase 4A (`provisional_pending_privacy_owner`).
- Zero household reference codes, raw survey answers, or internal database UUIDs exported in workbook cells.
