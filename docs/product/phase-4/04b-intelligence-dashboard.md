# Phase 4B — Intelligence Dashboard & Operational Command Centre

**Date:** 2026-12-20  
**Scope:** Existing React + Vite + TypeScript frontend only. Zero backend, database, migration, auth, or RBAC changes.

## 1. Implemented Dashboard Sections (`/intelligence`)

Accessible to `ADMIN` and `RESEARCHER` roles via `ProtectedRoute` in `frontend/src/App.tsx`:

- **Overview KPIs (`OverviewKpiGrid.tsx`):** `booth_active_coverage`, `references_assigned_share`, `unassigned_references`, `visit_1_progress`, `visit_2_progress`, `completed_submissions`, `pending_assignments`, and `declined_consent_share` with numerators, denominators, period labels, and suppression badges.
- **Booth Coverage (`CoverageAndProgressPanel.tsx`):** Table of verified booths registered in mapU with assigned/unassigned, Visit 1, Visit 2, and pending columns (never fabricates 48 booths).
- **Assignment Progress (`CoverageAndProgressPanel.tsx`):** Recharts donut composition chart (rendered only when both assigned and unassigned counts are unsuppressed) plus summary counts without household reference codes.
- **Survey Completion (`CoverageAndProgressPanel.tsx`):** Recharts horizontal bar chart and numerator/denominator cards for Visit 1, Visit 2, and total submitted visits.
- **Community Issues (`CommunityIssuesPanel.tsx`):** Question selector, Recharts horizontal bar chart of unsuppressed structured categories, accessible table with counts, shares, suppression status, and period delta when returned.
- **Evidence-Backed Insights (`InsightsAndHistoryPanel.tsx`):** Deterministic insight cards displaying category, description, numerator/denominator, period, `metric_ids`, `evidence_refs`, and `data_quality_note`.
- **Historical Context (`InsightsAndHistoryPanel.tsx`):** Displays `Unavailable` (never zeros) with reason when `status === "unavailable"`, or source attribution and SHA-256 checksum when verified data exists.

## 2. APIs Consumed (via existing cookie + CSRF `apiRequest`)

- `GET /api/v1/constituencies`, `GET /api/v1/booths`, `GET /api/v1/questionnaires`
- `GET /api/v1/intelligence/metrics/definitions`
- `GET /api/v1/intelligence/overview` / `GET /api/v1/intelligence/coverage`
- `GET /api/v1/intelligence/community-issues`
- `GET /api/v1/intelligence/insights`
- `GET /api/v1/intelligence/historical-context`

## 3. Frontend Files Changed

- Modified: `frontend/src/types/index.ts`, `frontend/src/App.tsx`, `frontend/src/components/Layout.tsx`.
- Added:
  - `frontend/src/pages/IntelligenceDashboardPage.tsx`
  - `frontend/src/components/intelligence/MetricFormat.tsx`
  - `frontend/src/components/intelligence/OverviewKpiGrid.tsx`
  - `frontend/src/components/intelligence/CoverageAndProgressPanel.tsx`
  - `frontend/src/components/intelligence/CommunityIssuesPanel.tsx`
  - `frontend/src/components/intelligence/InsightsAndHistoryPanel.tsx`

## 4. Privacy Presentation Safeguards & Limitations

- Displays a persistent notice that `N=10` suppression is provisional pending Privacy Owner approval and that this is a local synthetic-development build.
- Never reconstructs or computes suppressed metrics in the browser; charts withhold suppressed series and zero denominators display `—` / `0 / 0`.
- Filters (`constituency_id`, `booth_id`, `survey_version_id`, `period_start`, `period_end`) always re-query the backend.
- **Remaining Limitation:** Mandrem Form 20 booth-level election results remain unextracted (`historical-context` displays `Unavailable`). No Playwright browser suite is configured yet.
