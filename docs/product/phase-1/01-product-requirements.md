# 01 — Product requirements

## Vision and scope

Help an authorized field team coordinate voluntary, consent-based household issue surveys across one constituency and 48 booths, with operational coverage and privacy-protective aggregate reporting. Candidate receives executive aggregates only; no named respondent or voter profile. MVP: one constituency, configured booth registry, random references, five roles, assignments, approximately 10–15 approved structured questions, consent, Visit 1/2, drafts, submissions, coverage and suppressed aggregates. First production release adds approved reporting/export, audit, monitoring, recovery, accessibility and operational controls. Later: localization, offline drafts, additional constituencies and justified GIS. Out of scope: voter-roll matching, political preference scoring, persuasion, prediction, personalized targeting, scraping, campaign messaging, unrestricted respondent free text.

## Users and outcomes

Admin governs operations; coordinator completes assigned visits; field worker reports non-response-bearing operational coverage; researcher sees authorized aggregates; auditor sees system/audit metadata. Targets to baseline in pilot: ≥95% of submitted records have valid assignment/version/consent provenance; zero duplicate submitted visit numbers; ≥90% of coordinator task sessions complete without help (pilot usability); 100% of P0 acceptance tests pass before release; zero unauthorized cross-coordinator access in test suite. These are targets, not current results.

## Functional requirements

All requirements are **P0** unless stated. Cross-cutting sensitivity: assignments and operational references are confidential; response content is restricted; authentication/audit metadata is security-sensitive. `Coordinator`, `Admin`, etc. refer to the five-role matrix. Acceptance criteria are release gates.

| ID / title | Purpose; role | Preconditions and expected behavior | Acceptance criteria | Dependencies; sensitivity |
|---|---|---|---|---|
| FR-001 Authentication | Establish actor; all | Active account; secure login, session, logout, MFA challenge | Invalid credentials disclose no account state; MFA enforced for privileged roles; logout revokes session | Identity; credential metadata |
| FR-002 User/role administration | Least privilege; Admin | Admin manages approved accounts/roles; deactivate revokes sessions | Unauthorized role change denied and audited; deactivated account cannot act | FR-001; identity |
| FR-003 Geography registry | Operations structure; Admin | Manage one constituency, 48 booths | Booth has unique constituency code; invalid scope rejected | FR-002; operational |
| FR-004 Household references | Workflow handle; Admin | Create random nonsemantic reference, no name/address/contact | Duplicate rejected; API omits identity fields; reference not linked to electoral roll | FR-003; pseudonymous |
| FR-005 Assignments | Bound work; Admin | Assign references/booths to coordinator with effective interval | Coordinator sees only active assignments; change preserves historical visit actor | FR-002–004; confidential |
| FR-006 Questionnaire versions | Govern questions; Admin | Draft 10–15 structured items, options, required flags; publish immutable version | Published version cannot be edited; response option belongs to that version/question | Admin approval owner pending; responses |
| FR-007 Consent | Voluntariness; Coordinator | Explain purpose; record consent choice before questions | Refusal persists no answers and no response-bearing visit; only minimized refusal/attempt operational count if approved | FR-005/006; sensitive |
| FR-008 Visit lifecycle | Two-visit workflow; Coordinator | Assigned reference; Visit 2 only after submitted Visit 1 | DB unique `(reference_id,visit_number)`; server rejects out-of-order; immutable version pinned | FR-005–007; sensitive |
| FR-009 Drafts and resume | Weak network; Coordinator | Save incomplete draft and resume only own assigned work | Draft distinct from submitted; stale version conflict explicit; no duplicate drafts per visit slot | FR-008; responses |
| FR-010 Response validation/submission | Data integrity; Coordinator | Consented visit, valid version, options, required answers | Transaction atomically validates and submits; concurrent duplicate gets conflict; invalid ID rejected | FR-006–009; restricted |
| FR-011 Submission history | Follow-up; Coordinator | View own status and dates, no raw answers after submission unless explicitly approved | Other coordinator visit returns 404/403; list paginated and scoped | FR-008/010; confidential |
| FR-012 Coverage monitoring | Manage fieldwork; Admin/Researcher | Aggregate assigned/completed/pending counts by booth | Denominator, date, source and limitations shown; operational status only | FR-003/005/008; aggregates |
| FR-013 Issue analytics | Understand community issues; Admin/Researcher | Aggregate structured answer counts | Cells under approved minimum N suppressed; no respondent drill-through | FR-010; restricted aggregate |
| FR-014 Reports/exports | Controlled reporting; Admin | Generate authorized aggregate report | Export permission checked server-side, expiring link, audit event, suppression applied | FR-012/013; sensitive |
| FR-015 Historical statistics | Context; Admin/Researcher | Add separately sourced, dated aggregate historical data | Source/date/definition displayed; never joined to current respondent record | Source approval; public/aggregate |
| FR-016 Audit/health | Accountability; Auditor/Admin | Query metadata events and system health by scope | Immutable append-only event; no answer payload/secrets; access itself audited | all; security |

P1: localization, approved offline drafts after threat review, additional constituencies. P2: spatial analysis only with demonstrated need. Historical statistics are not part of the core MVP absent source approval.

## Non-functional targets

| Area | Proposed measurable target |
|---|---|
| Performance | p95 API reads <500 ms and submission <1 s at 100 concurrent simulated sessions, excluding network; dashboard <2 s for 48 booths |
| Availability | 99.9% monthly target after production operations are approved; not a guarantee |
| Security | TLS 1.2+; at-rest managed encryption; MFA privileged users; session rotation/revocation; zero critical/high findings at launch |
| Privacy | No direct identifiers in response schema/logs; all analytics small-cell threshold approved; retention schedule approved before collection |
| Accessibility | WCAG 2.2 AA target; keyboard complete, focus visible, contrast verified, touch targets ≥44 CSS px target |
| Reliability | Atomic submission; idempotency/conflict behavior; recoverable backups with quarterly restore rehearsal target |
| Recovery | Proposed RPO ≤24h, RTO ≤8h pending budget and approval |
| Mobile/network | Layout 360px+; usable on current supported Android Chrome; draft retry with visible sync state; offline support decision pending |
| Maintainability | TypeScript strict; module ownership; migrations reviewed/versioned; API OpenAPI; CI lint/type/security/acceptance gates |
| Scale | Initial load envelope 48 booths and 500 coordinators (planning assumption to validate); no distributed infrastructure without evidence |

