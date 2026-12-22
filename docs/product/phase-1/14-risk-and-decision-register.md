# Final decision register

No approval is inferred. Status `PENDING` means an authorized person must record a decision; recommendation is not approval. No owner names were supplied.

## Candidate / product-owner approvals

| ID | Decision and options | Recommendation/reason | Approver | Blocking phase/task | Status |
|---|---|---|---|---|---|
| PO-01 | Confirmed MVP scope: one constituency/48 booths; structured consent survey vs expanded scope | Confirm bounded scope; supports safe pilot | Candidate/Product Owner | P2 scope baseline | PENDING |
| PO-02 | Survey languages and translation/consent approver | Select launch languages and named reviewer before content freeze | Product Owner | P2 survey requirements; P3 questionnaire | PENDING |
| PO-03 | Refusal attempt retention: none vs aggregate count | No response-bearing records; retain minimum aggregate refusal only if approved | Product Owner + Privacy | P2 schema / P3 consent | PENDING |
| PO-04 | Coordinator count/devices/connectivity and offline drafts | Define cohort/device baseline; make offline capability evidence-led | Field Operations Owner | P2 sizing / P3 UX | PENDING |
| PO-05 | Booth boundary source, required reports, historical statistics | Authoritative source and report list; historical data separate | Product Owner | P2 registry / P4 analytics | PENDING |
| PO-06 | Household reference/legacy data disposition | Preserve originals, no PII import; authorize retention/deletion separately | Data Owner/Product Owner | P2 data plan | PENDING |

## Technical architecture approvals

| ID | Decision and options | Recommendation/reason | Approver | Blocking phase/task | Status |
|---|---|---|---|---|---|
| TA-01 | A current stack / B NestJS+Postgres / C hybrid | C: retain React/Vite and selectively reuse Express while PostgreSQL becomes sole write store; balances reuse and integrity | Technical Owner/Engineering Lead | P2 architecture baseline | PENDING |
| TA-02 | Preserve two DBs as-is vs select source/reconcile | Preserve both untouched; identify authoritative data/provenance; redacted-copy rehearsal only | Technical Owner + Data Owner | P2 migration plan | PENDING |
| TA-03 | Session auth design, five-role policy, API compatibility | Adopt server-managed sessions/MFA target; version APIs and avoid dual writes | Security/Technical Owner | P2 auth/API design | PENDING |
| TA-04 | Git absent: initialize/restore controlled repository and baseline | Require owner-controlled Git baseline before code change; no auto-init/commit | Repository Owner | P2 entry gate | PENDING |
| TA-05 | Backup method, custodian, retention/restore objective | SQLite consistent online snapshots, encrypted separate storage, verified restore | Data/Operations Owner | P2 before migration | PENDING |

## Legal / privacy approvals

| ID | Decision and options | Recommendation/reason | Approver | Blocking phase/task | Status |
|---|---|---|---|---|---|
| LP-01 | Applicable DPDP commencement/rules, IT/CERT-In and election obligations | Obtain qualified Indian counsel applicability memo using current Gazette sources | Qualified Indian Counsel | P2 collection design; P5 launch | PENDING |
| LP-02 | Lawful basis/notice/consent, age/safeguarding, retention/deletion and breach handling | Approve before any real respondent data collection | Privacy Owner + Counsel | P2 data design / P3 collection | PENDING |
| LP-03 | Small-cell threshold, exports and audit access | Approve suppression and report governance; default proposed N=10, not final | Privacy Owner | P2 analytics schema / P4 reports | PENDING |
| LP-04 | Existing SQLite records may contain personal/survey content | Determine data subject/provenance and lawful retention; restrict access; no transfer until decision | Data Owner + Counsel | P2 migration | PENDING |

## Budget approvals

| ID | Decision and options | Recommendation/reason | Approver | Blocking phase/task | Status |
|---|---|---|---|---|---|
| BA-01 | AWS Mumbai proposal vs other hosting/local | Obtain cost/security comparison; Mumbai is preference, not asserted mandate | Budget Owner + Technical Owner | P2 environment / P5 hosting | PENDING |
| BA-02 | Team capacity, vendor/tooling and operational support | Fund effort, security review, backups, monitoring and pilot | Sponsor/Budget Owner | P2 staffing / P5 launch | PENDING |

Decision changes require date, named approver and rationale recorded in this table. Until then all recommended architecture choices remain proposals.

## Consolidated owner decisions (evidence update, 2026-12-19)

Source: project owner's explicit written authorization in this conversation. Owner states they hold Product, Technical, Data, Privacy, Budget, Product/Brand and Sponsor responsibilities. Legal name/identity not provided; external name/signature fields remain blank. Each approval is recorded separately; qualified counsel is excluded.

| Decision | Recorded outcome | Evidence/status |
|---|---|---|
| Product vision, roadmap, one constituency/48 booths, five roles, 10–15 questions, two visits, coordinator-first workflow, aggregate dashboard, privacy baseline | APPROVED by project owner in Product Owner capacity | User-authored authorization, 2026-12-19; languages/offline/devices/reports remain open |
| Architecture C: React/Vite, selectively reused modular Express, PostgreSQL/Drizzle, sessions/Argon2id/admin TOTP, Docker, Vitest/Playwright; no rewrite | APPROVED by project owner in Technical Owner capacity | User-authored authorization, 2026-12-19; only approved scope; no migration/cutover approval |
| Preserve both SQLite databases; no merge/delete/row-count authority; provenance to be established | APPROVED by project owner in Data Owner capacity | User-authored authorization; preservation/backup work authorized |
| Privacy-by-design restrictions described in mandate | APPROVED by project owner in Privacy Owner capacity | User-authored authorization; qualified legal review PENDING |
| Local development/testing, no paid cloud spend | APPROVED by project owner in Budget Owner capacity | User-authored authorization; production spend PENDING |
| Supplied logo and navy/gold/red identity | APPROVED by project owner in Product/Brand Owner capacity | User-authored authorization; logo file unchanged |
| Overall five-phase product delivery direction | APPROVED by project owner as Sponsor | User-authored authorization; this is not Phase 2 authorization |

Approval source: user-authored consolidated owner sign-off instruction dated 2026-12-19. No legal name, independent identity verification or signature is claimed. Sponsor direction does not waive counsel review. Phase 2 remains NOT AUTHORIZED pending the legal condition and formal gate.
