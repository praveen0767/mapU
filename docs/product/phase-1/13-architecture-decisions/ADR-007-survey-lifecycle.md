# ADR-007 — Immutable version and visit slots

- Status: Proposed unless noted above
- Context: mapU serves one constituency and 48 booths with sensitive voluntary survey data.
- Problem: choose a feasible, secure implementation direction for a small team.
- Decision: Pin version; unique ref+visit slot; V2 requires submitted V1; refusal writes no answers. Accepted product invariant.
- Alternatives: retain current implementation where appropriate; alternatives recorded in decision text.
- Consequences: validate team expertise, cost and migration before Phase 2; no implementation authorization implied.
- Risks: assumptions may not match delivery team or candidate constraints.
