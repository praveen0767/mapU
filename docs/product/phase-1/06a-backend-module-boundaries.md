# 06a — Backend module boundaries (Python target proposal)

All modules are packages within one FastAPI process; no microservices. Status is proposed pending revised ADR-003 approval.

| Module | Responsibilities / owned data | Authorization and dependencies |
|---|---|---|
| core/config/database/security | settings, SQLAlchemy session, cryptography interfaces | secret config fails closed; shared infrastructure only |
| auth | password, activation, sessions, MFA | public login throttled; own session; audit port |
| users/roles | account, role, permission policy | Admin writes; deny by default |
| constituencies/booths | geography and approved provenance | Admin manage; scoped read |
| household references | random refs, status, booth | Admin CRUD; assigned scope; no identity attributes |
| assignments | effective assignment history | Admin create/end; scope policy |
| audit | append-only metadata events | Auditor read-only; never secrets/respondent content |
| health | health/readiness | sanitized dependency state |
| surveys/visits/responses | Phase 3 domain boundaries only | Do not implement survey workflows in Phase 2 |
| intelligence/reporting | approved aggregate data only, deterministic insights | Phase 4; Admin/Researcher scoped, suppression |

Use routers → application services → repositories; SQLAlchemy models remain behind module repositories. Shared types/schemas are Pydantic request/response models; avoid circular imports. Transactions owned by service use-case. Legacy Express is a separate migration source, not a permanent peer backend. No direct DB access from frontend or unrestricted intelligence query to response tables.
