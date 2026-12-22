# 25 — Intelligence engine architecture (Phase 4 design)

Python intelligence is a domain module inside the proposed FastAPI modular monolith, not a service. **Phase 4 only; no analytics engine is implemented here.**

```text
modules/intelligence/
  api/ (routers, Pydantic schemas)
  domain/ (metric definitions, insight policies)
  services/ (coverage, issue aggregates, historical context, deterministic insights, reports)
  repositories/ (approved aggregate views/read ports)
  pipelines/ (source validation, aggregation)
  tests/
```

PostgreSQL performs authorized SQL aggregation; Python validates inputs, applies approved suppression, derives metrics and emits evidence-linked deterministic insights. No ML/AI dependency; any future AI summarization is disabled by default and requires separate approval, aggregate-only input and human review. Intelligence repositories must access approved aggregate views, not unrestricted response records.

Every metric includes source/version, period, numerator, denominator, sample N where relevant, calculated timestamp and limitations. Suppression applies consistently to API, dashboard and exports, including complementary suppression against differencing. Threshold is pending Privacy Owner approval. No respondent-level or voter-level outputs, political inference, identity join, scoring, prediction or personalized targeting.

Proposed Phase 4 routes: `GET /api/v1/intelligence/overview`, `/coverage`, `/booths`, `/community-issues`, `/historical-context`, `/insights`, `/reports`, `/metrics/definitions`. Admin/Researcher authorization and geographic scoping required. Reports must not imply voluntary survey represents the electorate. Historical aggregates are separately governed with official publisher, publication date, period, scope, version and verification status. No electoral-roll identities or individual voting histories.

Phase 2 establishes Python module boundary/contracts only after ADR approval; Phase 3 creates consented structured survey data; Phase 4 builds validated aggregation and reporting; Phase 5 validates accuracy, privacy, suppression, performance and recovery.
