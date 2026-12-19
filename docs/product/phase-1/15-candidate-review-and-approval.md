# 15 — Candidate review and Phase 2 decisions

mapU is planned as a secure mobile field-operations tool for voluntary community issue surveys across one constituency and 48 booths. It helps an authorized team organize visits and understand operational coverage without building voter identities or individual political profiles.

A coordinator signs in, sees assigned random household references, checks whether Visit 1 or eligible Visit 2 is due, explains the survey, asks for consent, and records structured answers only after consent. A refusal ends the survey without recording answers. The coordinator can save a draft and later submit; Visit 2 follows a successfully submitted Visit 1.

The candidate-facing view is an executive dashboard with assigned/completed/pending counts, booth-level coverage, and aggregate issue summaries. Every report should show dates, sample, denominator, source and limitations; small groups are suppressed. Historical statistics remain separate from current feedback.

The design protects respondents by excluding names, contact details, electoral-roll matching and political support scores. Random references still carry re-identification risk, so access is scoped and retention must be decided before collection.

MVP: authentication and five roles, one constituency/48-booth registry, references and assignments, approved 10–15-question versioned survey, consent/refusal, drafts, two visits and aggregate coverage. Five phases: discovery (this packet), secure foundation, survey MVP, administration/intelligence, then hardening/pilot/launch.

Timeline estimates are effort ranges, not calendar promises: Phase 2 6–9 person-weeks; Phase 3 6–9; Phase 4 5–8; Phase 5 4–7, excluding procurement and review delays. Hosting, devices and staffing budget are unresolved; AWS Mumbai is only a proposal. Risks include legacy database fields, connectivity, small samples, retention/legal review and missing booth boundaries.

## Decisions requested before Phase 2

1. Approve product scope and prohibition on voter identity matching/individual political profiling.
2. Choose A/B/C architecture; recommendation C is React/Vite + modular Express + PostgreSQL, pending Technical Owner approval. Decide disposition of both local databases.
3. Approve languages, questionnaire/consent owner, respondent age/safeguarding policy and refusal-count policy.
4. Decide offline draft need, coordinator cohort/devices/connectivity and booth boundary source.
5. Approve data retention, small-cell threshold, reports, historical sources, hosting budget/region and security operations.
6. Obtain qualified Indian legal review of applicable commencement, privacy, security and election requirements.
7. Verify official logo visually and approve the planned web asset path.

No feature described here is claimed live or approved. Navy `#0B1F49` anchors the identity, gold `#D4B875` is a restrained accent, and red `#A1130C` is used sparingly.

