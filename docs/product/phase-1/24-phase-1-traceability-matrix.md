# 24 — Phase 1 requirements traceability matrix

P0 traceability summary based on PRD IDs. API endpoints refer to proposed `/api/v1`; no API is implemented by this document. Acceptance IDs are planned tests, not run results.

| Requirement | Feature / role | Module | Data entity | API | Test | Phase |
|---|---|---|---|---|---|---|
| FR-001 | Login/MFA/session; all | Authentication | users, sessions | `/auth/*` | AT-01 | P2 |
| FR-002 | Roles and user lifecycle; Admin | User Management | users, roles, user_roles | `/users` | AT-01 | P2 |
| FR-003 | Constituency/booth registry; Admin | Geography | constituencies, booths | `/constituency`, `/booths` | AT-02 | P2 |
| FR-004 | Random reference; Admin | Reference | household_references | `/references` (add explicitly to API baseline) | AT-02 | P2 |
| FR-005 | Scoped assignment; Admin/Coordinator | Assignment | coordinator_assignments | `/assignments`, `/me/assignments` | AT-02 | P2 |
| FR-006 | Versioned questions; Admin | Survey | survey_versions, questions, options | `/surveys`, `/admin/survey-versions` | AT-03 | P2 foundation; P3 use |
| FR-007 | Consent/refusal; Coordinator | Visit | visits/consent | `/visits/decline`, drafts | AT-04 | P3 |
| FR-008 | V1/V2 state; Coordinator | Visit | visits | `/visits/*` | AT-04 | P3 |
| FR-009 | Draft/resume; Coordinator | Visit | visits, responses | `/visits/drafts`, `/visits/{id}/draft` | AT-04 | P3 |
| FR-010 | Validation/atomic submit; Coordinator | Visit/Response | visits, responses, selected_options | `/visits/{id}/submit` | AT-04 | P3 |
| FR-011 | Own submission history; Coordinator | Visit | visits | `/me/submissions` | AT-05 | P3 |
| FR-012 | Coverage; Admin/Researcher | Analytics | assignment, booth, visits | `/analytics/coverage` | AT-06 | P4 |
| FR-013 | Issue aggregates; Admin/Researcher | Analytics | responses, options | `/analytics/issues` | AT-06 | P4 |
| FR-014 | Controlled report; Admin | Export | export_records | `/exports` | AT-07 | P4 |
| FR-015 | Separate historical stats; Admin/Researcher | Analytics | approved historical dataset (not yet modeled) | `/analytics/historical` (pending contract) | AT-06 | P4, optional |
| FR-016 | Audit/health; Auditor/Admin | Audit/System | audit_events | `/audit-events` | AT-08 | P2 |

**Traceability gaps corrected for owner review:** `07-api-contract.md` previously omitted reference CRUD, consent refusal route, and historical endpoint detail. These are required additions before Phase 2 API baseline; proposed contracts: Admin-only paginated `GET/POST /references`, `PATCH /references/{id}`; Coordinator `POST /visits/decline` accepts reference/slot/outcome with no answer fields and persists no visit/response; historical endpoint remains out of MVP until source and scope approved. `05-data-model` must add `sessions`, explicit `visit_consent` (or consent fields on visits only for consented visits), and separately scoped `historical_statistics` only if approved. Do not add refusal table without Product/Privacy approval. P2 backlog must include these schema/API contract amendments before implementation.

All FR-001–016 map to proposed modules, entities, APIs, acceptance tests and phases. Approval remains pending; P0 requirement detail in PRD still uses concise table form and must be expanded with role-specific preconditions/dependencies before implementation planning if owners need finer test case granularity.
