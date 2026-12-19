# 02 — Roles and permissions

All checks apply server-side at route/service and query level. Client navigation is convenience only. Every object lookup binds role, constituency/booth scope, assignment interval and object ID. Use deny-by-default policies; database constraints/RLS may reinforce but never replace service authorization. No coordinator may query another coordinator's response or submission. Admin access to responses should be limited to aggregate services; routine Admin screens never expose raw answers.

| Capability | Admin | Researcher | Coordinator | Field Worker | Auditor |
|---|---|---|---|---|---|
| Read/manage users and roles | read/create/update/deactivate/assign | — | self only | self only | audit metadata only |
| Constituency/booth | CRUD/assign | read authorized aggregate | assigned scope | assigned scope | metadata |
| Household references | CRUD | aggregates only | assigned read; no identity | assigned operational read | — |
| Survey versions/questions | CRUD/publish | approved definition read | active assigned version | — | — |
| Coverage updates | read/update | read aggregate | own submission status | create/update permitted operational status | — |
| Raw responses | no routine access | — | own draft before submit; history metadata only | — | — |
| Aggregate analytics | read | authorized read | — | own operational status | — |
| Export | create/retrieve aggregate only | no unless expressly scoped | — | — | — |
| Audit | read | — | own security history where approved | — | read authorized system events |
| Delete | deactivate/retention workflow; no hard delete visits | — | draft discard request | correct own status request | — |

Database roles: application service uses separate least-privilege DB identity; migration identity separate. PostgreSQL row-level security is a defense-in-depth option to evaluate in implementation. Sensitive access and export require audit; audit actors cannot inspect response content. Geographic scope is derived from server-side assignment, never trusted from client-supplied booth IDs.
