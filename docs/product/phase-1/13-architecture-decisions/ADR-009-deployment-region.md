# ADR-009 — AWS Mumbai proposal

- Status: Proposed unless noted above
- Context: mapU serves one constituency and 48 booths with sensitive voluntary survey data.
- Problem: choose a feasible, secure implementation direction for a small team.
- Decision: ECS/RDS/S3 in ap-south-1 for regional operations, subject to cost/legal/owner approval; not asserted legal mandate. Pending.
- Alternatives: retain current implementation where appropriate; alternatives recorded in decision text.
- Consequences: validate team expertise, cost and migration before Phase 2; no implementation authorization implied.
- Risks: assumptions may not match delivery team or candidate constraints.
