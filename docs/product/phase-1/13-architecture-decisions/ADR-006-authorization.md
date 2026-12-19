# ADR-006 — Role and assignment scopes

- Status: Proposed unless noted above
- Context: mapU serves one constituency and 48 booths with sensitive voluntary survey data.
- Problem: choose a feasible, secure implementation direction for a small team.
- Decision: Five roles plus object/geography checks; hidden nav insufficient. DB RLS defense optional. Accepted design constraint.
- Alternatives: retain current implementation where appropriate; alternatives recorded in decision text.
- Consequences: validate team expertise, cost and migration before Phase 2; no implementation authorization implied.
- Risks: assumptions may not match delivery team or candidate constraints.
