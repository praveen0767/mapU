# 12 — Engineering backlog

Hierarchy: Product → Phase → Epic → Feature → task → acceptance. Estimates in days; IDs stable. No progress claimed.

## Phase 1 detailed

| ID | Task / result | Priority, dependency, estimate | Acceptance |
|---|---|---|---|
| MAPU-P1-T001 | Inspect workspace/code/assets without mutation | P0, —, 1d | assessment distinguishes evidence/assumptions |
| MAPU-P1-T002 | Define scope/FR/NFR | P0, T001, 2d | stable IDs, testable P0 |
| MAPU-P1-T003 | Define role/object authorization | P0, T002, 1d | five-role matrix, server enforcement |
| MAPU-P1-T004 | Map journeys/page states | P0, T002–3, 1d | coordinator and four other role flows |
| MAPU-P1-T005 | Specify brand-aware UX | P0, T001, 2d | palette/logo status/screens/accessibility |
| MAPU-P1-T006 | Design schema/lifecycle | P0, T002, 2d | constraints cover race/sequence/version/consent |
| MAPU-P1-T007 | Decide architecture/module boundaries | P0, T001/6, 2d | modular boundaries/deployment documented |
| MAPU-P1-T008 | Specify API contracts | P0, T003/6/7, 2d | roles, schemas, errors, pagination |
| MAPU-P1-T009 | Threat/legal research and privacy plan | P0, T002, 2d | official dated sources and counsel questions |
| MAPU-P1-T010 | Define analytics and QA traceability | P0, T002/6/8, 2d | each P0 linked to acceptance test |
| MAPU-P1-T011 | Roadmap/backlog/ADRs/register | P0, T001–10, 2d | owners, dependencies, open decisions |
| MAPU-P1-T012 | Consistency and readiness audit | P0, all, 1d | docs exist; gaps explicitly marked |

## Later phases

- `MAPU-P2-EP01` foundation: `MAPU-P2-T001` app/CI shell; `T002` PostgreSQL migrations; `T003` session/MFA; `T004` roles/scopes; `T005` booth/reference/assignment; `T006` audit/local+staging. Exit: data/security acceptance approved.
- `MAPU-P3-EP01` survey: `MAPU-P3-T001` consent gate; `T002` immutable questionnaire; `T003` mobile form/drafts; `T004` V1/V2 transaction/history. Exit: lifecycle and device acceptance.
- `MAPU-P4-EP01` intelligence: `MAPU-P4-T001` coverage; `T002` aggregate issue metrics; `T003` admin question tools; `T004` suppressed exports/historical source. Exit: privacy review.
- `MAPU-P5-EP01` launch: `MAPU-P5-T001` security/performance; `T002` backup/restore/monitoring; `T003` pilot/training; `T004` release approval. Exit: sign-offs. Dependencies follow roadmap critical path. Estimates for these feature tasks to be sized during planning; no fabricated points.
