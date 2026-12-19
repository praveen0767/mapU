# 11 — Five-phase roadmap

Effort estimates are engineering person-weeks, planning only; validate team size, language and hosting. No future phase is complete.

| Phase | Objective/epics and deliverables | Dependencies, risks and acceptance/exit | Estimate |
|---|---|---|---|
| 1 Discovery/design | PRD, roles, journeys/brand, schema/API, architecture/security, QA/backlog | Current packet; candidate approves key decisions and open requirements | 3–5 |
| 2 Secure foundation | app setup, DB migrations, auth/MFA, roles/scopes, constituency/48 booths, refs/assignments, audit, local/staging | Phase 1 approval, stack/budget, legacy data disposition; negative auth tests, migrations reversible, staging reviewed | 6–9 |
| 3 Core survey MVP | consent, versioned questionnaire, coordinator landing/form, drafts, V1/V2, validation/history/persistence | Phase 2; questionnaire owner/languages/connectivity; lifecycle suite passes | 6–9 |
| 4 Admin intelligence | dashboard, booth coverage, question admin, aggregate insights, historical sources, reports/exports | Phase 3, boundaries/sources/threshold approved; suppression/export tests pass | 5–8 |
| 5 Hardening/launch | security/performance/network audits, monitoring, backup restore, production, pilot, training/release | Phases 2–4, legal/security approval, budget; launch gate and candidate approval | 4–7 |

Critical path: legal/product decisions and repository disposition → Phase 2 identity/data foundations → Phase 3 consent/visit integrity → Phase 4 aggregate export → Phase 5 controlled pilot. Timelines depend on a small team, procurement and feedback cycles; no calendar commitment yet.
