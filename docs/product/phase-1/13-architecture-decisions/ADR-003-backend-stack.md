# ADR-003 — Backend framework strategy

- Status: **Recommended, pending Technical Owner approval**
- Context: The workspace contains a functioning Express 4 backend with routers, visit/analytics services, migration runner and API clients. The product needs stronger authorization boundaries and a relational production database; team experience is unknown.
- Problem: Decide whether a full NestJS rewrite is justified now.
- Decision: Recommend Architecture C: retain Express initially, establish explicit modules/service interfaces and test boundaries, and selectively reuse code only after privacy/security review. PostgreSQL adoption is a separate decision. Reassess NestJS only if the Technical Owner demonstrates team familiarity and measurable value that offsets rewrite cost.
- Alternatives: A retain Express + SQLite; B replace Express with NestJS and adopt PostgreSQL; C modular Express + PostgreSQL evolution.
- Consequences: Preserves route/UI integration and reduces framework transition risk; still requires schema/API/auth changes and disciplined module boundaries. Legacy API compatibility needs versioning/deprecation. No dual writes.
- Risks: Express structure may resist boundaries; existing code may not be safe to reuse. Require endpoint authorization review, contract tests and migration plan.
- Approval evidence: Technical Owner __________ Signature __________ Date __________ Decision __________
