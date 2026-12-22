# Phase 4A — Deterministic Intelligence Engine Foundation

**Date:** 2026-12-19  
**Scope:** Python backend only (`apps/api/src/mapu_api/modules/intelligence/`). Local PostgreSQL, synthetic data only. No frontend dashboard changes, no ML/AI dependencies, no new Alembic migrations.

## 1. Module Architecture

```text
apps/api/src/mapu_api/modules/intelligence/
├── domain/
│   ├── metrics.py        # 11 canonical MetricDefinition records
│   ├── suppression.py    # Primary, complementary, and differencing suppression
│   └── insights.py       # Deterministic, evidence-linked insight rules
├── repositories/
│   └── aggregate_queries.py  # Pure SQLAlchemy GROUP BY aggregate queries
├── schemas.py            # Frozen Pydantic response schemas
├── services.py           # Field ops, community issues, insights, HistoricalContextPort
└── router.py             # Read-only /api/v1/intelligence/* endpoints
```

Metric calculations and suppression logic live in `domain/` independently of FastAPI routing. All database reads use SQL `GROUP BY` / `COUNT` aggregations; no raw `Response` rows, `text_value` strings, or `HouseholdReference` codes are ever returned.

## 2. Metric Definitions

- `references_assigned_share`: distinct references with current non-cancelled assignment / cohort references.
- `unassigned_references`: references in `available` status / cohort references.
- `visit_1_progress`: submitted Visit 1 in window / current assigned references in cohort.
- `visit_2_progress`: submitted Visit 2 in window / eligible assignments with submitted Visit 1 (any date).
- `pending_assignments`: non-terminal assignments (`assigned`, `pending`, `in_progress`) / current assigned references.
- `declined_consent_share`: declined assignments (no response-bearing visit) / current assigned references.
- `completed_submissions`: submitted Visit 1 + Visit 2 in window / current assigned references.
- `booth_active_coverage`: booths with >= 1 assignment / total booths in authorised scope.
- `issue_option_share`: submitted responses selecting option / submitted responses answering question.
- `issue_yes_share`: submitted responses with matching boolean / submitted responses answering yes/no question.
- `issue_period_delta`: percentage-point change vs comparison period when both periods clear suppression.

## 3. Read-Only API Contracts (`/api/v1/intelligence`)

All endpoints require authentication, `geography:read` permission, `ADMIN` or `RESEARCHER` role, and valid geographic scope (`403 SCOPE_DENIED` otherwise).

- `GET /metrics/definitions` — canonical metric definitions catalog.
- `GET /overview` — scope-level summary metrics + paginated booth coverage (`limit` 1..100, `offset`).
- `GET /coverage` — booth coverage & summary metrics (optional `constituency_id`, `booth_id`, `period_start`, `period_end`).
- `GET /booths` — paginated `list[BoothCoverage]`.
- `GET /assignment-progress` — assignment progress metrics.
- `GET /survey-completion` — Visit 1 / Visit 2 completion metrics.
- `GET /community-issues` — structured `single_choice`, `multiple_choice`, and `yes_no` aggregate distributions from submitted visits (optional `survey_version_id`, `compare_start`, `compare_end`).
- `GET /insights` — deterministic evidence-linked operational and community-issue insights.
- `GET /historical-context` — `HistoricalContextPort` backed by `election_events` / `booth_election_results`; returns `status="unavailable"` when no verified booth-level results exist (never zero).

## 4. Privacy & Suppression Safeguards

- **Provisional Policy:** `SuppressionPolicy(min_cell_size=10, policy_version="provisional-min10-v1", policy_status="provisional_pending_privacy_owner")` per `09-analytics-reporting-design.md`. Exposed in every response's `suppression` metadata.
- **Primary Suppression:** non-zero counts `< 10` return `count=None`, `suppressed=True`, `reason="below_minimum_cell_size"`.
- **Complementary Suppression:** when exactly one non-zero cell in a partition is primarily suppressed (or binary complement `denominator - numerator` is in `1..9`), the smallest remaining non-zero cell (or numerator) is also suppressed to block subtraction from totals.
- **Overlapping-Filter / Differencing Guard:** filtered queries (`booth_id` or date window) compare `subset_total` against `full_scope_total`; if `0 < (full_scope_total - subset_total) < min_cell_size`, non-zero cells are suppressed with `reason="differencing_risk"`.
- **No Raw / Free-Text Exposure:** `short_structured` and `numeric` raw values are excluded from `community-issues`. No voter identity, political inference, targeting, or AI calls exist.

## 5. Historical Data Limitation

- Mandrem 2022 Form 20 PDF (`mandrem_2022_form20.pdf`) is downloaded as a scanned image with no embedded text layer and has **0** imported rows in `booth_election_results`.
- `GET /api/v1/intelligence/historical-context` explicitly returns `status="unavailable"` with `source_reference=null` even if an `ElectionEvent` metadata row exists without verified booth-level results.

## 6. Remaining Dependencies

- Formal Privacy Owner sign-off on the provisional minimum-cell threshold (`N=10`) and complementary suppression policy.
- Qualified Indian Counsel legal review before any real-world or production data collection.
- Verified non-scanned Mandrem Form 20 booth-level CSV/JSON import before enabling historical context comparisons.
