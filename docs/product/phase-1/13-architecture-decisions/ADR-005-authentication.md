# ADR-005 — Sessions and MFA

- Status: Proposed unless noted above
- Context: mapU serves one constituency and 48 booths with sensitive voluntary survey data.
- Problem: choose a feasible, secure implementation direction for a small team.
- Decision: Revocable server-managed sessions reduce browser token exposure; alternatives JWT. MFA privileged users. Proposed.
- Alternatives: retain current implementation where appropriate; alternatives recorded in decision text.
- Consequences: validate team expertise, cost and migration before Phase 2; no implementation authorization implied.
- Risks: assumptions may not match delivery team or candidate constraints.
