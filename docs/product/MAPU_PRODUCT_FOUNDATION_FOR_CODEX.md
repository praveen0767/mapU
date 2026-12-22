# mapU — End-to-End Product Foundation for Codex

**Document type:** Product foundation / engineering context / product contract  
**Audience:** Codex, product engineering, backend, frontend, data, QA, security and operations  
**Purpose:** Explain what mapU is, why it exists, how the complete product should work, and the constraints every implementation must preserve.  
**Status:** Foundational product context. This document does not itself authorize production deployment, collection of real-world responses, legal processing, or work outside the currently approved development scope.  
**Initial operating context:** One pilot constituency configured with approximately 48 booths. Treat this as pilot configuration, not a hard-coded product limit.  
**Date:** 19 December 2026

---

## 0. Read this first — the product contract

mapU is a **structured field-research, survey-operations, and aggregate community-insight platform** for constituency-level research. It replaces fragmented manual collection and spreadsheet consolidation with a controlled system in which authorised users configure research operations, assign field work, record voluntary survey responses, monitor operational coverage, analyse community issues in aggregate, and produce evidence-backed reports and Excel exports.

The product is not merely a survey form, a spreadsheet, a CRM, a voter database, or a generic analytics dashboard. It is an integrated operational control plane for a governed research process:

1. Configure the research geography and its hierarchy.
2. Create authorised users and assign role-based access.
3. Define a controlled survey using a limited set of approved questions.
4. Create random operational household references and distribute assignments.
5. Let field workers conduct voluntary, consent-first visits and save/resume work.
6. Validate and submit completed responses.
7. Monitor field execution and data quality.
8. Produce aggregate analysis of operational performance and community-reported issues.
9. Present evidence-backed findings in a readable dashboard and export approved aggregate data to Excel and an authorised local or cloud destination.
10. Preserve auditability, privacy, access boundaries, and traceability throughout the lifecycle.

### Non-negotiable product boundaries

- Do not create a voter identity database.
- Do not store voter names, phone numbers, family-member details, electoral-roll identity fields, or other direct personal identifiers as part of the household survey workflow.
- Do not match a household reference to an electoral-roll record or any named person.
- Do not create individual political-preference profiles, party-support scores, voting-intention scores, persuasion likelihood, turnout predictions about identifiable people, or individual-level political classifications.
- Do not enable individual political targeting, persuasion recommendations, campaign segmentation, or personalised political messaging.
- Do not scrape WhatsApp groups, private messages, or contact lists.
- Do not expose raw household-level answers to candidate-facing or broad reporting audiences. Reporting must be aggregate, appropriately suppressed, and governed by role permissions.
- A random operational household reference is a workflow handle; it is **not automatically proof of anonymity**. Treat it as potentially linkable operational data and protect it accordingly.
- Consent must precede answer collection. A person who declines must not produce a response-bearing visit, answer set, or survey submission. Do not retain refusal details or identity information. A minimal non-response operational count/status may be considered only if the approved data model and privacy review explicitly permit it.
- Use synthetic data in the current local-development phase. Do not import real household, voter, electoral-roll, or survey data.
- Historical public election statistics, if later approved, must be stored and presented as a separate, cited data source. Never merge them with internal survey records as though they were the same evidence.

When a feature request conflicts with these rules, preserve the rules and report the conflict. Do not implement the feature quietly.

---

## 1. The problem mapU solves

Field research commonly becomes fragmented across paper forms, messaging applications, individual spreadsheets, manually maintained assignment lists, and ad-hoc reporting. This creates operational and analytical problems:

- Managers cannot reliably see which booths or assigned areas have been covered.
- Assignment ownership and completion status are difficult to reconcile.
- Field teams may use inconsistent question wording or collection methods.
- A partly completed interaction can be lost or duplicated.
- Managers may not know whether a number represents assigned households, attempted visits, consented participants, completed submissions, or valid answers.
- Data gets copied between spreadsheets, creating stale versions and inconsistent totals.
- Community-reported issues are difficult to group, quantify, compare, and communicate with supporting evidence.
- Report narratives can become detached from their source data, denominator, date range, or methodology.
- Access to operational data can be broader than necessary, and changes may not be traceable.

mapU addresses these issues by making the workflow and its data model explicit. The database is the authoritative operational record. Dashboards and exports are generated views of approved records, not separate sources of truth.

### Product outcome

An authorised operator should be able to answer, with traceable evidence:

- What research geography and booth structure are configured?
- Which teams and field workers are authorised for each scope?
- What work is assigned, pending, in progress, submitted, or awaiting review?
- What is the verified level of coverage, and what denominator was used?
- What community issues are being reported in aggregate?
- How do issue categories vary over an explicitly selected time period or geography, subject to privacy suppression?
- Which data and calculation support each displayed insight?
- When was a report generated, from which data range, under which filters, and by whom?
- Which version of an export was sent to which authorised destination?

The platform should favour operational clarity and evidence quality over decorative charts or speculative predictions.

---

## 2. Product principles

### 2.1 One authoritative record

PostgreSQL is the primary application datastore. A response should be recorded once through the application and then used by dashboards, reports, and exports. Excel is an output format, not a competing database. Do not build workflows that require manually editing an exported workbook and importing it back as an alternate source of truth unless a separately approved reconciliation feature is specified.

### 2.2 Hierarchy-first access

Users should see only the constituencies, booths, assignments, teams, submissions, and aggregates that their role and assigned scope permit. The hierarchy must be enforced by the backend on every relevant request, not merely hidden in the frontend.

### 2.3 Consent-first collection

The field workflow must establish and record the approved consent state before any answer can be entered or persisted. Declining is a valid outcome and must not create response content.

### 2.4 Minimal collection

Collect only the information needed to administer the research workflow and answer the approved research questions. Do not add identity fields “for convenience.” Do not assume that more data makes the platform better.

### 2.5 Aggregate insight, not individual profiling

The Intelligence module describes field operations and community issues at properly aggregated levels. It must not infer or score an individual's political views or likely behaviour.

### 2.6 Evidence before narrative

Every metric and insight needs a defined calculation, source, time window, denominator, sample size where applicable, and suppression treatment. A generated sentence must never invent or embellish numerical claims.

### 2.7 Modular Python backend

The active application backend is Python. Use a modular FastAPI application, not a new Express or NestJS backend. Existing Express source may be inspected and selectively ported where useful, but it must not remain a competing active backend. Preserve the existing React/Vite frontend and migrate behaviour carefully rather than rewriting working screens without reason.

### 2.8 Build in authorised phases

Do not jump from infrastructure setup into the complete product in one uncontrolled implementation. Follow the approved phase roadmap and the current authorisation gate. Current local synthetic-data foundation work is narrower than production or real survey operation.

---

## 3. Users, roles, and hierarchy

The currently defined product roles are:

1. **Admin**
2. **Researcher**
3. **Coordinator**
4. **Field Worker**
5. **Auditor**

Do not invent additional active roles without a product decision. In particular, a candidate-facing reporting audience is a use case and dashboard destination; it is not automatically a sixth privileged application role. The exact access mechanism for that audience must follow the approved permission design.

### 3.1 Admin

The Admin is responsible for platform and research-operation administration within the authority granted to that account.

Expected capabilities, subject to the approved role-permission matrix:
- Manage authorised users and account lifecycle.
- Configure the pilot research workspace and constituency structure.
- Maintain booth records and hierarchy.
- Assign roles and permitted geographic scopes.
- Configure approved operational settings.
- Review platform health, audit events, and access activity.
- View operational dashboards and approved aggregate reports.
- Authorise or initiate approved exports.

Admin access is not a reason to bypass privacy controls, consent, audit logging, or the separation between current survey data and external historical data.

### 3.2 Researcher

The Researcher owns the research definition and the quality of the instrument, within the approvals granted.

Expected capabilities:
- Review and manage the approved survey instrument and its versions.
- Maintain question wording, order, response types, validation rules, and required/optional status where these are specified.
- Review data-quality summaries and aggregate issue categories.
- Inspect aggregate findings within authorised scope.
- Prepare evidence-backed report narratives and analysis definitions.

A Researcher must not silently alter an active survey version in a way that changes the meaning of already collected responses. Survey versions and effective dates should be explicit.

### 3.3 Coordinator

The Coordinator manages field execution for an assigned geographic or organisational scope.

Expected capabilities:
- View only the booths, teams, and assignments within their permitted scope.
- Assign or distribute approved operational work to authorised field workers.
- Monitor assignment progress and submission status.
- Identify operational gaps, incomplete work, and workload imbalance.
- Review submissions only to the extent permitted by the approved workflow.
- Escalate data-quality or operational problems.

A Coordinator must not be able to expand their own scope, change another constituency's data, or view unrestricted records outside their assignment boundary.

### 3.4 Field Worker

The Field Worker uses the mobile-friendly field interface to conduct assigned research visits.

Expected capabilities:
- Sign in securely.
- See only their own assignments and the minimum information needed to execute them.
- Open an assigned random household reference.
- Explain the approved research purpose and consent notice.
- Record consent before opening the response form.
- Complete the approved structured questions after consent.
- Save a draft and resume later when the workflow allows it.
- Complete the defined Visit 1 / Visit 2 process.
- Submit completed work and view their own submission status/history.

The Field Worker must not see other field workers' private assignments, other constituencies, unrestricted exports, audit administration, or any identity-matching facility.

### 3.5 Auditor

The Auditor is a controlled oversight role.

Expected capabilities:
- Read relevant audit events and evidence of administrative changes.
- Review access history and approved workflow records.
- Verify that operational actions and data changes are attributable to authorised users.
- Inspect aggregate or record-level evidence only where the approved audit mandate permits it.

The Auditor should be read-only by default. Do not grant modification rights merely because the Auditor needs visibility.

### 3.6 Hierarchical model

The initial operating hierarchy is conceptually:

```text
mapU workspace / organisation boundary
└── Research operation
    └── Constituency
        └── Booth
            └── Coordinator scope / team
                └── Field Worker
                    └── Assigned random household references
                        └── Consent-gated visit workflow
                            └── Survey submission
```

Important rules:
- The pilot's approximately 48 booths are configuration data, not a hard-coded maximum or assumption for every deployment.
- A user may have more than one scope only if the approved permission model permits it.
- Scope inheritance must be explicit and testable. A user assigned to one booth does not automatically gain access to every booth in the constituency unless the role design grants that scope.
- Every API request that reads or changes scoped information must enforce scope on the server.
- Changing a user's role or scope must be auditable and take effect according to a defined session/authorization policy.
- Do not use frontend route hiding as an access-control mechanism.

### 3.7 Candidate-facing dashboard audience

The product direction includes a clear dashboard that can communicate constituency-level operational coverage and aggregate community issues to an authorised decision-making audience. Keep this as a distinct presentation/use case. Before implementation, use the approved role matrix to determine whether it is:

- an Admin/Researcher view,
- a tightly scoped read-only report view, or
- a separately approved audience/role in a future product decision.

Do not give this audience access to household-level submissions, raw responses, personal records, or field-worker administration by default.

---

## 4. End-to-end product lifecycle

The product should support the lifecycle below. The lifecycle explains the intended product, not a claim that every stage is already implemented.

### Stage A — Workspace and research-operation setup

An authorised Admin establishes the workspace and the research operation. The operation has a name, purpose, active period, configured constituency, and authorised owners. Only approved settings should be configurable; avoid arbitrary custom settings that have no product requirement.

The platform should establish:
- Workspace/operation identity.
- Constituency and booth hierarchy.
- User accounts and role assignments.
- Geographic or operational scope assignments.
- Audit trail for setup and permission changes.

For the initial pilot, configure one constituency and its booth records. The application must not assume all future operations have the same geography or booth count.

### Stage B — Research instrument setup

An authorised Researcher defines or selects a controlled questionnaire containing approximately 10–15 predefined questions for the intended pilot.

The instrument should support, as specified by the approved data model:
- Stable question identifiers.
- Human-readable question text.
- Question order.
- Response type and permitted options.
- Required/optional state.
- Validation constraints.
- Survey version and active dates.
- Published/retired state or an equivalent controlled lifecycle.

Do not invent the actual question wording, answer choices, consent language, or political categories. Obtain them from the approved research instrument. Avoid open-ended identity collection or free-text fields unless specifically justified and approved; free text can unintentionally contain personal data.

Changing a questionnaire must not retroactively change how earlier answers are interpreted. Persist the survey version used for each submission.

### Stage C — Operational household references and assignments

The system creates or imports only approved, non-identifying operational references. A reference must be randomly generated or generated by a secure scheme; do not derive it from a person's name, phone number, electoral-roll number, address, or other identity attribute.

The reference supports assignment and workflow continuity. It does not mean that mapU has verified who lives at a location. The product's permitted meaning and source of these references must be clear in the data dictionary.

An authorised Coordinator assigns references to Field Workers within the permitted booth/team scope. Assignment records should answer:
- Which operational reference is assigned?
- To which authorised worker or team?
- Under which booth and coordinator scope?
- Who created or changed the assignment?
- When did the assignment become active or cease to be active?
- What is its current operational status?

Avoid duplicate active assignments where the workflow does not allow them. Reassignment must be auditable and must not silently move submitted response ownership.

### Stage D — Field worker opens an assignment

The Field Worker signs in and sees a focused “My Assignments” experience. The list contains only their active permitted assignments and minimal workflow metadata.

For each assignment, show a clear status and a way to continue the next permitted action. The worker should not need to understand database concepts, booth administration, or analytics to complete field work.

A reference can be opened to begin the visit process. The interface must clearly distinguish an unvisited assignment, a saved draft, a completed first visit, a second visit due, and a completed submission where those statuses are supported by the approved workflow.

### Stage E — Consent-first visit

Before any answer input becomes available:

1. Show the approved research purpose and consent wording.
2. Make voluntary participation clear.
3. Explain that declining does not affect the person and does not require answers.
4. Capture only the approved consent outcome and minimal evidence required by the approved data model.
5. Do not show the answer form until consent is accepted.

If consent is declined:
- Do not create a response-bearing visit.
- Do not create answers or a survey submission.
- Do not capture a person's identity or a refusal explanation.
- Do not allow the worker to bypass the consent gate by using a direct API call.
- Any minimal operational accounting of a declined interaction must be separately authorised and privacy-reviewed. Do not assume it is permitted.

The backend, not just the UI, must enforce this sequence.

### Stage F — Structured response capture and save/resume

After consent is accepted, the Field Worker can answer the currently approved 10–15 structured questions.

Expected behaviour:
- Validate response type and allowed values on both client and server.
- Save a draft safely where the approved workflow allows it.
- Permit the worker to resume their own draft without creating duplicate submissions.
- Make save state visible: unsaved, saving, saved, or error.
- Prevent invalid transitions and duplicate final submission.
- Preserve the survey version and relevant workflow timestamps.
- Ensure a lost network connection does not falsely tell the worker that data was saved.
- Do not expose another worker's draft.

Do not silently overwrite a newer version of a draft. Use optimistic concurrency/version checks or an equivalent safe mechanism if concurrent modification is possible.

### Stage G — Two-visit workflow

The field process has a Visit 1 / Visit 2 concept. The intended flow is:

```text
Assigned reference
      ↓
Visit 1: consent gate
      ↓
Consent accepted
      ↓
Approved survey interaction / save progress
      ↓
Visit 1 state recorded
      ↓
Visit 2 becomes due when the approved workflow requires it
      ↓
Visit 2: continue the authorised interaction
      ↓
Validate and submit
      ↓
My Submissions / completion status
```

The exact purpose of Visit 2, which answers can be changed, whether it is a follow-up or continuation, allowed time window, and final completion rules must come from the approved requirements. Do not invent these rules. Preserve separate visit evidence where the data model requires it; do not collapse two operational events into one ambiguous timestamp.

The UI must make the next action obvious and prevent accidental duplicate visits. A visit cannot contain answers unless the associated consent requirements have been satisfied.

### Stage H — Submission and quality control

On submission, the backend validates:
- Authenticated user and active session.
- Role and assignment scope.
- Reference assignment ownership.
- Consent prerequisite.
- Active survey version.
- Required answers and valid response values.
- Visit-state transition.
- Duplicate submission/idempotency conditions.

Store attribution to the acting account and timestamps without collecting respondent identity. Record important changes as audit events. Define whether coordinator or researcher review is required from the existing requirements; do not invent an approval queue if it is not specified.

The Field Worker should have a “My Submissions” screen showing their own operational history and current statuses, without exposing unrestricted constituency data.

### Stage I — Operational monitoring

Authorised managers use operational dashboards to monitor execution. These dashboards answer questions such as:
- How many references are configured and assigned?
- How many assignments remain pending?
- How many visits have been recorded under the permitted consent workflow?
- How many submissions have been completed or are awaiting an authorised next step?
- Which booths have low or incomplete operational coverage?
- Are workloads distributed unevenly across authorised teams?
- Are there data-quality or synchronization problems?

Every percentage must state its numerator and denominator or make them readily inspectable. Do not label attempted visits as completed surveys or assigned references as surveyed households. Use precise metric names.

### Stage J — Aggregate community-issue analysis

Once the authorised survey dataset exists, the Intelligence module can compute aggregate patterns from structured responses. Examples of safe analytical outputs include:
- Distribution of approved issue categories in the collected sample.
- Counts and proportions by permitted geography and time period, where cell sizes are safe.
- Changes in issue frequency across comparable collection periods.
- Coverage-aware comparisons that disclose differing sample sizes and collection windows.
- Data-quality and response-completeness indicators.

Do not infer political affiliation, party preference, voting intent, persuasion opportunity, or likely behaviour for individuals or small groups. Do not treat a convenience sample as a representative constituency estimate. Every chart and narrative must explain the scope and limitations of the data.

### Stage K — Storytelling dashboard and reporting

The reporting experience should transform verified aggregate figures into a coherent narrative:

1. What was measured?
2. What is the period and geographic scope?
3. How much data supports the finding?
4. What is the relevant denominator?
5. What is the main observable pattern?
6. How does it compare with a valid baseline, if one exists?
7. What limitations, missing coverage, or suppression apply?
8. Where can an authorised reviewer inspect the underlying calculation or source definition?

A narrative is an explanation of verified facts, not an opportunity to manufacture certainty. If AI-assisted wording is introduced later, use deterministic calculations as the numeric source of truth, provide only approved aggregates to the model, require human review, and keep AI disabled by default until explicitly approved.

### Stage L — Export to Excel and approved destination

The product direction includes storing data in PostgreSQL and producing Excel files for an authorised local destination or an approved cloud destination such as Google Drive.

The export system should be designed as a governed reporting pipeline:

1. An authorised user selects a permitted report/export definition.
2. Backend re-checks role, scope, time range and suppression rules.
3. The system creates a consistent snapshot or query result for that export.
4. It generates an `.xlsx` workbook with clear sheet names, headings, metric definitions, date range, filters, denominator/sample-size notes, and generation timestamp.
5. It records an export job/audit event: requester, report definition, filters, generation time, output version, destination and outcome.
6. It writes to an authorised local location or uses a separately approved, user-authorised Drive integration.
7. It avoids personal or household-level response exports unless a separate, explicit, privacy-approved requirement exists. The default reporting export is aggregate.

Do not store Drive credentials in source code. Do not assume OAuth, a connected Drive account, or a production cloud destination already exists. Until approved and configured, implement/test local export generation with synthetic data only.

The workbook must not be the master dataset. Corrections happen in the application through authorised workflows, then a new export version is generated.

---

## 5. Main product surfaces and screens

The exact existing frontend routes must be inspected before changes. The following is a conceptual information architecture; reuse existing screens and components where they already meet the requirements.

### 5.1 Authentication and account surfaces

- Sign-in.
- MFA challenge/enrolment where enabled.
- Session expiry and sign-out.
- Account profile/security settings permitted by the role.
- Access-denied and session-expired states.

### 5.2 Admin workspace

- Overview: operational health and authorised high-level indicators.
- Constituencies and booths: hierarchy configuration.
- Users and roles: account management and scopes.
- Assignments: authorised allocation and status.
- Audit: security-sensitive actions and administrative history.
- Settings: approved operation-level configuration.

### 5.3 Researcher workspace

- Survey instrument overview.
- Question and version management, when authorised.
- Aggregate data-quality view.
- Community issue analysis.
- Insight/report preparation and review.

### 5.4 Coordinator workspace

- Coordinator overview for assigned scope.
- Booth/team progress.
- Worker assignment and workload view.
- Pending/in-progress/completed work.
- Operational exceptions and escalation.

### 5.5 Field Worker workspace

- My Assignments.
- Assignment detail and operational reference.
- Consent screen.
- Survey form.
- Save/resume draft.
- Visit 1 / Visit 2 status and next action.
- My Submissions.

The field experience should be mobile-first, low-friction, readable outdoors, tolerant of intermittent connectivity where the approved implementation supports it, and explicit about save failures. Do not claim offline support unless it is actually implemented and tested.

### 5.6 Reporting / candidate-facing presentation

- Executive overview using aggregate data only.
- Operational coverage and field progress.
- Community issue distribution and trends.
- Evidence notes, period, scope, denominators and sample sizes.
- Export history and report metadata for authorised users.

A visually attractive dashboard is not sufficient if the metric definitions and source provenance are absent. Use restrained institutional visual design, not generic flashy SaaS styling.

---

## 6. Conceptual data architecture

The existing Phase 1 database design and approved data dictionary are authoritative. The items below describe domain concepts so Codex understands the relationships; they are **not permission to invent a final schema**.

### 6.1 Core platform concepts

- Workspace / organisation boundary, if supported by the approved design.
- Research operation or project.
- Constituency.
- Booth.
- User account.
- Role assignment.
- Geographic/operational scope grant.
- Team or coordinator-to-worker relationship, if defined in the approved model.
- Session and authentication event.
- Audit event.

### 6.2 Field-operation concepts

- Random operational household reference.
- Assignment and assignment history.
- Visit event and visit state.
- Consent outcome/evidence as narrowly approved.
- Survey instrument and version.
- Question definition and version.
- Survey submission.
- Structured answer associated with a submission and question version.
- Submission status/review event, if the requirements define review.

### 6.3 Intelligence and reporting concepts

- Metric definition/version.
- Aggregation run or reproducible query definition where needed.
- Insight record with source, calculation, period, scope and evidence.
- Report definition/version.
- Export job and export audit record.
- Historical public aggregate dataset and source citation, kept separate from survey submissions.

### 6.4 Data integrity requirements

- Use primary keys that are stable and non-identifying.
- Add foreign keys for required relationships.
- Use database constraints for critical invariants where appropriate.
- Store timestamps consistently; define timezone handling explicitly.
- Use migrations for schema evolution; do not make untracked production schema edits.
- Make retryable writes idempotent where duplicate requests are possible.
- Preserve survey and question versions used by every submission.
- Track important assignment, permission, and status changes.
- Avoid storing respondent identity or unnecessary free text.
- Define retention and deletion behaviour only from approved policy; do not invent a retention period.

### 6.5 Legacy database caution

There are two legacy SQLite databases with different contents and provenance that have been backed up and integrity-checked independently. Neither is established as authoritative. They are outside the present PostgreSQL foundation task. Do not inspect, migrate, merge, import, update, or delete them unless a separate explicit, evidence-backed migration decision is made. A larger row count is not proof of authority.

---

## 7. Intelligence module — a first-class Python domain

Intelligence is a first-class backend module, not a separate frontend-only calculation layer and not a collection of arbitrary AI prompts. It belongs within the Python application as a modular domain, with deterministic SQL/Python computation and explicit contracts.

Proposed conceptual boundary:

```text
apps/api/src/mapu_api/modules/intelligence/
├── field_operations/
├── community_issues/
├── historical_context/
├── evidence_engine/
├── reporting/
└── shared/                 # shared metric and provenance contracts, if needed
```

Use the repository's existing module conventions if they differ; do not force this exact tree where it creates unnecessary churn.

### 7.1 Field Operations Intelligence

Purpose: explain how the field operation is performing.

Possible metrics:
- Assigned references by booth and authorised scope.
- Assignment completion and pending work.
- Visit and submission progress, with precise state definitions.
- Workload by authorised team/worker at operational level.
- Time-based progress and bottleneck indicators.
- Data completeness and operational exception rates.

This module must distinguish operational activity from survey participation. An assignment is not a completed survey; an attempted interaction is not a consented response.

### 7.2 Community Issue Intelligence

Purpose: summarise approved structured issues raised in the survey sample.

Possible outputs:
- Frequency by approved issue category.
- Percentage of valid responses mentioning a category, with its denominator stated.
- Comparable period-to-period changes where instrument and sampling are comparable.
- Booth/constituency aggregates only when minimum-cell and reconstruction protections permit.
- Missingness and response completeness.

Do not infer personal ideology, party preference, vote choice, voting likelihood, or persuasion potential. Do not use the module to produce individual or household recommendations.

### 7.3 Historical Data Context

Purpose: provide context from verified public aggregate datasets, when separately approved.

Rules:
- Keep historical election results and public statistics in a distinct schema/domain/source lineage from internal survey responses.
- Record source publisher, exact document/dataset, date, geographic definition, retrieval date, and any transformation.
- Do not assume constituency/booth boundaries are stable across years.
- Do not compare incompatible geographies or periods without disclosing the mismatch.
- Never attribute historic public results to current survey respondents.
- Do not acquire or process electoral-roll personal records as part of this historical aggregate context.

### 7.4 Evidence-based Insight Engine

Purpose: generate reproducible statements about observed aggregate patterns.

Each insight should carry, as appropriate:
- Stable insight identifier.
- Metric/calculation version.
- Source dataset and query/version.
- Constituency/booth scope.
- Time window.
- Numerator and denominator.
- Sample size.
- Comparison baseline, if any.
- Suppression state/reason.
- Generated timestamp.
- Confidence/limitation note based on data quality, not a fabricated statistical certainty.

The engine should prefer deterministic rules and SQL/Python calculations. Do not generate predictions or rank people/households.

### 7.5 Reporting and narratives

Purpose: turn verified metrics into a clear, reviewable report.

The narrative layer can explain what a metric means and what changed, but cannot change the numeric source of truth. An optional AI component, if separately authorised in a later phase, may help draft plain-language descriptions from approved aggregate facts. It must:
- Be disabled by default.
- Receive only minimum approved aggregate information.
- Never receive raw household records or personal data.
- Never invent, recalculate, or alter figures.
- Include the source metric IDs/definitions.
- Be subject to human review and approval.
- Be clearly distinguished from deterministic calculations.

### 7.6 Statistical honesty

A survey sample is not automatically representative of the whole constituency. The dashboard must not display population-level conclusions unless the methodology supports them. Where there is no validated sampling design, label findings as observations in the collected sample. Avoid causal statements from descriptive data. Show sample size and collection period. Suppress small cells and prevent reconstruction through combinations of filters or repeated queries.

The exact minimum cell size, complementary suppression method, and permitted filter combinations require approved privacy/statistical policy. Do not select a threshold by guesswork.

---

## 8. Dashboard and data-storytelling standards

The dashboard should be designed around a small set of trustworthy questions, not a wall of charts.

### 8.1 Operational dashboard

Potential sections:
- Overall field progress.
- Booth-level coverage status.
- Assignment status distribution.
- Visit/submission completion funnel.
- Workload and operational exceptions.
- Data completeness/validation status.

Every card should have a tooltip or detail view defining exactly what it counts.

### 8.2 Community issue dashboard

Potential sections:
- Most frequently reported issue categories in the sample.
- Category distribution over the selected collection period.
- Trend by comparable period.
- Aggregate geographic comparison where safe.
- Sample size, valid-answer denominator, missingness and limitations.

Do not use labels such as “voter sentiment,” “party strength,” “support base,” “swing voters,” or “persuadable segment” for this dataset. Use neutral descriptions such as “reported community issues in the collected sample.”

### 8.3 Storytelling pattern

A useful story card has:
- Clear finding title.
- Plain-language explanation.
- Metric value and unit.
- Numerator/denominator or sample size.
- Period and geography.
- Comparison baseline, if valid.
- Source/provenance reference.
- Limitation/suppression note.

Do not show a percentage without its denominator context. Do not compare two values if the underlying survey versions, periods, coverage or populations are not comparable.

### 8.4 Visual design direction

Use the existing mapU brand assets and verified palette. The current brand direction is a restrained institutional navy/gold/red system:

| Token | Value | Intended use |
|---|---|---|
| Navy | `#0B1F49` | Primary brand/navigation |
| Deep Navy | `#061637` | Dark emphasis |
| Secondary Navy | `#102A5C` | Supporting surfaces |
| Navy Tint | `#EAF0F8` | Subtle selected/soft backgrounds |
| Gold | `#D4B875` | Restrained accent |
| Light Gold | `#E0D0A8` | Secondary accent |
| Accessible Gold Text | `#76591F` | Gold-toned text on white |
| Red | `#A1130C` | Carefully limited critical/destructive state |
| Canvas | `#F5F7FB` | Main background |
| White | `#FFFFFF` | Cards/surfaces |
| Text | `#172033` | Main text |
| Muted | `#667085` | Secondary text |
| Border | `#E2E7EF` | Dividers and borders |

Use the original logo at `D:\mapU\logo.png` as a source asset. Preserve it byte-for-byte. Do not redraw, recolour, crop destructively, or replace it without explicit instruction. Ensure accessible contrast (WCAG 2.2 AA target), keyboard usability, responsive layouts and visible focus states. Red should be reserved for meaningful errors/destructive states rather than decorative use.

---

## 9. Security, privacy, and governance

Security is an architectural property, not a final checklist.

### 9.1 Authentication

The target design uses:
- FastAPI-managed authentication.
- Strong password hashing using Argon2id.
- Secure server-side sessions.
- HttpOnly cookies with appropriate Secure and SameSite settings in the relevant environment.
- CSRF protection for cookie-authenticated state-changing requests.
- TOTP MFA where enabled/required by the approved security design.
- Session rotation/expiry and revocation rules.

Do not store plaintext passwords, MFA secrets in logs, session tokens in local storage, or credentials in source control. Do not implement custom cryptography.

### 9.2 Authorisation

- Use server-side role-based access control plus geographic/operational scope checks.
- Deny by default.
- Enforce permissions on every API endpoint and object lookup.
- Prevent insecure direct object reference (IDOR) access by guessing another record's ID.
- Audit privilege changes and sensitive data access where required.
- Test access using each of the five roles and negative cases.

### 9.3 Data protection

- Minimise collection.
- Separate identity/authentication data from survey-response content.
- Do not collect respondent identifiers.
- Protect operational references as potentially linkable data.
- Use TLS for network transport in deployed environments.
- Use appropriate database/file permissions and encryption controls for the eventual deployment environment.
- Do not include sensitive values in logs, exceptions, analytics events, or exports.
- Keep development synthetic data clearly distinguishable from real operational data.

### 9.4 Auditability

Audit at least security-relevant and business-critical actions, according to the approved audit policy:
- Sign-in failures/successes and session security events.
- Role and scope changes.
- Assignment creation/change/reassignment.
- Survey instrument publication/version changes.
- Consent-gated workflow transitions where approved.
- Submission creation/update/finalisation.
- Export generation and destination outcome.
- Administrative settings changes.

Audit records should identify the acting account and action/time, not respondent identity. Do not allow ordinary users to alter audit history.

### 9.5 Retention, deletion, and legal review

Do not invent retention periods, lawful basis, consent wording, data-subject process, or legal conclusions. Those need approved policy and qualified Indian legal review. Build configurable boundaries only where justified, and keep the product blocked from real-data/production operation until the required review and approvals are completed.

### 9.6 Reporting privacy

- Apply small-cell suppression.
- Consider complementary suppression and query-combination/reconstruction risk.
- Do not display row-level survey answers in broad dashboards.
- Do not expose a downloadable raw-answer workbook by default.
- Make export permissions at least as restrictive as dashboard permissions.
- Log export jobs and destinations.

---

## 10. Technical architecture target

### 10.1 Frontend

- React + Vite + TypeScript.
- Preserve existing functioning UI and component patterns where possible.
- Use typed API contracts generated or derived from the FastAPI OpenAPI specification where practical.
- Keep business calculations and access-control decisions on the backend.
- Use responsive, accessible components with consistent mapU design tokens.
- Field-worker flows should be mobile-first.

Node.js may remain a frontend build/dev tool. It must not become a second application backend.

### 10.2 Backend

- Python application backend end-to-end.
- FastAPI for HTTP APIs.
- Uvicorn for ASGI serving.
- Pydantic v2 for validation and settings/contracts.
- SQLAlchemy 2.x for ORM/Core and session management.
- Psycopg 3 as the PostgreSQL driver.
- Alembic for migrations.
- Pytest and HTTPX/TestClient for tests.
- Ruff for linting/formatting.
- Mypy or Pyright where adopted consistently by the project.
- `pyproject.toml`, `uv`, and `uv.lock` for reproducible dependencies.

Use a modular monolith initially. Do not split into microservices without demonstrated need.

### 10.3 Database

- PostgreSQL 17 for local development foundation currently in place.
- SQLAlchemy-managed connections and sessions.
- Alembic-controlled schema migrations.
- Database constraints and indexes aligned with the approved schema.
- Separate configuration for local, test and future production environments.
- Never use the legacy SQLite files as an automatic fallback.

PostGIS is optional and should be introduced only if an approved geospatial feature requires it.

### 10.4 Backend module boundaries

Use clear domain boundaries, following the Phase 1 architecture documents and actual repository structure:

```text
mapu_api/
├── core/                 # settings, database, security primitives, shared config
├── api/                  # routers, dependency injection, API versioning
├── modules/
│   ├── identity/         # users, roles, sessions, access control
│   ├── geography/        # constituency and booth hierarchy
│   ├── assignments/     # coordinator/worker assignments
│   ├── research/         # survey instrument and versioning
│   ├── fieldwork/        # consent-gated visits, drafts, submissions
│   ├── intelligence/    # deterministic aggregate analysis
│   ├── reporting/        # report definitions and Excel export
│   └── audit/            # audit events and review
└── main.py               # application creation and startup
```

This is a conceptual map. Reuse existing naming and established module boundaries if the repository already has a better structure. Avoid speculative empty packages with no contract or tests.

### 10.5 API principles

- Version public API routes where appropriate.
- Validate request and response schemas with Pydantic.
- Return consistent error shapes and appropriate HTTP statuses.
- Enforce role/scope checks in shared dependencies or domain services, not duplicated ad hoc in each route.
- Use pagination for growing collections.
- Make state-changing operations idempotent where clients may retry.
- Avoid returning hidden or unnecessary fields.
- Do not let API response shape leak ORM internals.
- Document request/response semantics in OpenAPI and tests.

### 10.6 Configuration and secrets

- Use environment-driven settings.
- `.env.docker` is local-only and must remain Git-ignored.
- `.env.example` files contain placeholders only.
- Never commit credentials or print secret values.
- Fail clearly when required configuration is missing.
- Do not hardcode local passwords, API keys, OAuth secrets, or session secrets.

---

## 11. Current engineering state and immediate implementation boundary

The following is the reported local foundation state as of 19 December 2026. Codex must verify it in the repository and running environment before relying on it.

### Reported completed

- Docker Engine and Docker Compose are installed and operational.
- PostgreSQL 17.12 is running in container `mapu-postgres-dev`.
- Database and user are `mapu_dev`.
- Named volume is `mapu_mapu_postgres_dev`.
- Port is bound to `127.0.0.1:5432` only.
- Container restart policy is `unless-stopped`.
- `pg_isready` health check succeeds.
- Local password is held in ignored root `.env.docker`; do not expose it.
- `git check-ignore` was used to verify the local secret file is ignored.
- SQLAlchemy engine/session factory and a `SELECT 1` readiness check have been added to `apps/api/src/mapu_api/core/database.py` and the readiness endpoint.
- `uv.lock` was refreshed.

### Known unfinished items

- Root-level pytest invocation needs project configuration corrected so no manual `--override-ini` option is required.
- Ruff import-order/style findings remain.
- App process needs a safe, repeatable way to load local database settings.
- A real SQLAlchemy/PostgreSQL integration test remains to be added and verified.
- Alembic infrastructure and approved schema migrations remain unfinished.
- A synthetic insert/read-back persistence test across a controlled container restart remains pending.
- Authentication, roles, geography, assignments, survey workflow, Intelligence features, dashboards, and reporting have not been established by this database task.

### Immediate task boundary

The current engineering task is to complete and verify the secure **local Python/PostgreSQL foundation**. Prioritise test configuration, Ruff, secret-safe environment loading, actual SQLAlchemy connectivity, database-aware readiness, and Alembic infrastructure. Do not start survey collection, authentication/RBAC, analytics dashboards, or production deployment just because the database is available.

The current local development authorisation is for synthetic-data foundation work. Full Phase 2 and production operation remain subject to the applicable approval gates, including independent legal review. Internal owner approvals do not replace qualified legal counsel review.

---

## 12. Delivery roadmap — what belongs in each phase

The five-phase product roadmap is the governing delivery sequence. Align exact sprint names and acceptance criteria with the detailed Phase 1 roadmap and backlog in the repository.

### Phase 1 — Discovery and system design

Purpose: establish product requirements and engineering decisions before major implementation.

Includes:
- Product requirements and scope.
- Five-role permission model.
- User journeys and information architecture.
- UX/design specification and brand verification.
- Data model/database design.
- System architecture and backend module boundaries.
- API contract.
- Security, privacy and compliance analysis.
- Analytics/reporting design.
- QA acceptance strategy.
- Roadmap, backlog, architecture decisions, risk register and approval packets.

Reported status has been **ready for owner approval / owner approvals recorded in the user's stated internal capacities**, while independent legal review remains pending. Verify the latest repository gate documents rather than relying only on this summary.

### Phase 2 — Secure platform foundation

Purpose: build the safe platform substrate.

Expected scope, subject to the current authorisation gate:
- Python FastAPI application foundation.
- PostgreSQL and Alembic.
- Authentication/session security.
- Five-role RBAC and scope enforcement.
- Constituency/booth hierarchy.
- User and operational assignment foundations.
- Audit logging and observability.
- API contracts and tests.
- Local development configuration and container workflow.
- Python Intelligence module boundary/contracts only where appropriate.

The user has explicitly directed that the complete backend be Python, not Express or NestJS. Preserve the React/Vite frontend. Selectively port relevant existing Express behaviour into Python after inspecting and testing it. Do not keep two active backends.

### Phase 3 — Core survey MVP

Purpose: implement the real controlled field-research journey after the required gates are satisfied.

Expected scope:
- Approved survey instrument and versioning.
- Assignment-to-field-worker workflow.
- Random operational household references.
- Consent-first interaction.
- Structured question capture.
- Draft save/resume.
- Visit 1 / Visit 2 lifecycle.
- Submission validation and “My Submissions.”
- Coordinator visibility into permitted progress.
- Functional tests covering the complete field journey.

No real survey data collection before required privacy/legal/operational approval.

### Phase 4 — Administration and Intelligence

Purpose: provide decision-quality aggregate operational and community insights.

Expected scope:
- Operational coverage and progress dashboards.
- Aggregate community issue analysis.
- Denominator/sample-size-aware metrics.
- Small-cell and reconstruction protections.
- Evidence-backed insight engine.
- Historical public aggregate context, if separately approved and sourced.
- Storytelling dashboard and report generation.
- Excel exports and authorised destination integration.
- Human-reviewed narrative support if approved.

Advanced Intelligence belongs here after the relevant survey dataset and methodology exist. Do not fabricate metrics before data exists.

### Phase 5 — Production hardening, pilot and launch

Purpose: prepare an approved, tested system for controlled operation.

Expected scope:
- Threat modelling and security testing.
- Independent privacy/legal review and sign-offs.
- Performance/load testing against agreed targets.
- Backup and restore drills.
- Monitoring/alerting and incident response.
- Deployment hardening and secrets management.
- Accessibility and device/browser verification.
- User training and support process.
- Controlled pilot acceptance and launch decision.

Do not describe a local development environment as production-ready.

---

## 13. Quality attributes and acceptance expectations

### Functional correctness

- Each role sees only permitted screens and data.
- Scope restrictions are enforced by backend tests, including direct API requests.
- Consent is a hard prerequisite for answers.
- A declined interaction creates no response-bearing visit or submission.
- Draft save/resume does not duplicate data.
- Visit state transitions are deterministic and validated.
- Survey version is preserved with each submission.
- Dashboard metrics use named definitions and correct denominators.
- Exports are generated from authoritative data and apply the same privacy rules as the dashboard.

### Reliability

- Database failures produce a clear not-ready/unavailable state.
- Do not claim the application is ready when PostgreSQL is unavailable if the endpoint promises database readiness.
- Use bounded connection pools and safe transaction management.
- Handle retries and duplicate requests deliberately.
- Do not report a save as successful until the database operation has succeeded.
- Maintain tested backup/restore procedures before production.

### Security

- No secret in Git, browser storage, response payloads, logs or test output.
- No cross-role or cross-scope data leakage.
- No IDOR for assignment, reference, submission or export identifiers.
- Audit sensitive changes.
- Session and CSRF controls tested.
- Dependency and container configuration reviewed before production.

### Accessibility and usability

- Responsive layouts.
- Keyboard-accessible controls and visible focus.
- WCAG 2.2 AA contrast target.
- Clear field validation and actionable error messages.
- Mobile-first field workflow.
- Explicit save status and recovery behaviour.
- Consistent navigation and terminology across roles.

### Data quality and statistical integrity

- Define every metric in a data dictionary.
- Distinguish assignment, attempt, consent, valid response and completed submission.
- Display denominators/sample sizes.
- Use comparable periods/instruments for trend comparisons.
- Avoid claiming representativeness without a validated method.
- Apply suppression and guard against filter-based reconstruction.
- Preserve source and calculation provenance for insights and exports.

---

## 14. Minimum end-to-end acceptance scenarios for the complete product

These scenarios are the intended product acceptance backbone. Implement them in the phases where their prerequisites are authorised.

### Scenario 1 — Admin configures a pilot

Given an authorised Admin, when they create or activate a research operation and configure the constituency/booth structure, then the system persists it in PostgreSQL, enforces unique/valid relationships, and records the administrative changes in the audit trail.

### Scenario 2 — Access scope is enforced

Given users in different roles and booth scopes, when each user requests a protected record through the API, then they can access only the records their role and scope permit. Directly guessing another record ID must not bypass this rule.

### Scenario 3 — Coordinator assigns field work

Given a Coordinator with an authorised scope and eligible Field Workers, when the Coordinator assigns operational references, then only valid references and workers within scope can be assigned. The assignment and any reassignment are attributable and auditable.

### Scenario 4 — Field Worker sees only own work

Given a Field Worker, when they sign in, then “My Assignments” contains only their permitted assignments. They cannot enumerate other workers' assignments by changing an identifier or calling an API directly.

### Scenario 5 — Consent is required

Given an assigned operational reference, when the respondent declines consent, then no answer form is available and no response-bearing visit, answer set, or survey submission is created.

### Scenario 6 — Consent permits structured capture

Given consent is accepted under the approved wording, when the worker completes valid questions, then the backend validates the survey version, question identifiers and response values and stores the draft/submission against the correct operational reference and acting account without respondent identity.

### Scenario 7 — Draft can be resumed safely

Given a valid saved draft, when the same authorised worker resumes it, then the saved answers and state are restored. Retrying a save does not create duplicate submissions or visits.

### Scenario 8 — Two-visit flow is deterministic

Given a submission requiring Visit 1 and Visit 2, when each visit is completed, then valid state transitions are enforced and the UI clearly indicates the next action. The precise business rules must match the approved workflow specification.

### Scenario 9 — Operational dashboard has honest denominators

Given synthetic operational records, when an authorised manager opens the dashboard, then each coverage metric uses the correct defined population and distinguishes assignments from visits, consented records and completed submissions.

### Scenario 10 — Aggregate issue reporting is privacy-safe

Given approved synthetic survey responses, when a Researcher or authorised reporting user views issue patterns, then only permitted aggregates are shown, sample sizes and denominators are visible, and small-cell/reconstruction protections are applied.

### Scenario 11 — Excel export is traceable

Given a user with export permission, when they generate an aggregate workbook, then the export contains the selected scope/period, metric definitions and generation metadata, respects suppression, and records who generated it and the destination outcome.

### Scenario 12 — Historical context remains separate

Given a verified public aggregate historical dataset, when an authorised Researcher adds it, then source citations and geography/time definitions are preserved and the data remains separate from current survey submissions.

---

## 15. Explicit unresolved decisions — do not silently invent answers

Codex must inspect the Phase 1 documents and decision register for the latest answer. Where no approved answer exists, keep the implementation behind a clear interface or mark it blocked rather than inventing product policy.

Examples of decisions that require authoritative requirements/policy:

- Exact constituency name and authoritative geography source for the pilot.
- Exact booth list and whether it is final.
- Whether multi-constituency or multi-tenant operation is required in the first release.
- Exact survey questions, answer options, required flags and validation rules.
- Exact consent notice, language variants and consent evidence requirements.
- Exact meaning, trigger, timing and editing rules for Visit 2.
- Whether and how a declined interaction can be counted operationally without storing response-bearing data.
- Who may see individual operational submissions for quality review.
- Approved small-cell suppression threshold and complementary suppression policy.
- Retention, deletion, correction and incident-response policies.
- Whether historical aggregate election data is required, which official sources are authoritative, and which geography mappings are valid.
- Which audience may access the candidate-facing or executive reporting view.
- Exact Excel workbook layout, approved metrics and local export destination.
- Whether Google Drive integration is required for the first release, which account owns it, and the approved OAuth/permission model.
- Whether offline field capture is required and the conflict/reconciliation rules if it is.
- Hosting, budget, deployment region and production operational ownership.
- Qualified legal counsel's independent review and any resulting product changes.

Do not ask the user to repeat information that already exists in the repository. Search and read the relevant Phase 1 source first. Ask only when a material decision remains unresolved and cannot be safely deferred.

---

## 16. Instructions to Codex — how to work on this repository

Treat this document as the end-to-end product orientation, not as a replacement for detailed requirements, database design, API contract, role matrix, security/privacy plan, ADRs, risk register, or authorisation gate.

Before implementing any feature:

1. Inspect the current branch, Git status and diff. Preserve all user changes.
2. Read the relevant Phase 1 product and technical documents, especially requirements, role permissions, user journeys, database design, architecture/module boundaries, API contract, security/privacy, reporting, QA strategy, roadmap, backlog, ADRs, risk register, traceability matrix and gate documents.
3. Inspect the actual codebase and tests. Do not assume a file, route, table or feature exists merely because this document describes the target product.
4. Identify the phase and authorised scope for the requested work.
5. Write or update a concise implementation plan only when the task warrants it; then execute the work rather than stopping at plans.
6. Prefer small, testable, reversible changes.
7. Use Python for all active backend business logic. Keep React/Vite for the frontend.
8. Use PostgreSQL and Alembic for the new backend. Do not silently fall back to SQLite.
9. Keep secrets in ignored environment files or a proper secret manager; never display them.
10. Add tests for the behaviour, permissions, negative cases and important failure paths.
11. Run formatting, linting, unit tests and relevant integration tests.
12. Inspect the final diff and report exactly what was changed and verified.

### Repository preservation rules

- Do not overwrite functioning frontend screens simply to match a new visual preference.
- Do not delete the existing Express code until its behaviour has been inventoried, selectively ported, tested and a separate retirement decision has been recorded.
- Do not modify the original `D:\mapU\logo.png` asset.
- Do not alter either legacy SQLite database or its preservation backups.
- Do not delete Docker volumes or use destructive Docker cleanup commands.
- Do not commit `.env.docker`, secrets, real data, or local database files.
- Do not make a Git commit unless explicitly requested.
- Do not claim tests, legal reviews, migration, integration, or deployment succeeded unless they were actually run and their results were inspected.

### Definition of a good Codex result

A good result is not the number of files changed. It is a working, tested, auditable implementation that matches the approved product behaviour and does not weaken privacy or authorisation. When blocked, provide the exact missing decision and leave the repository in a coherent state.

---

## 17. Terminology — use these words consistently

| Term | Meaning |
|---|---|
| Workspace | The governed application/research operating boundary, as defined by the approved model. |
| Research operation | A defined research activity with an owner, period, geography and approved instrument. |
| Constituency | A configured research geography. |
| Booth | A subdivision within the configured constituency hierarchy. |
| Operational household reference | A random, non-identifying workflow handle used for assignment continuity; not proof of respondent identity or anonymity. |
| Assignment | The authorised allocation of an operational reference to a worker/team and scope. |
| Visit | A distinct field interaction event in the approved Visit 1 / Visit 2 lifecycle. |
| Consent | The voluntary decision required before answer capture. |
| Draft | A saved, incomplete survey interaction that may be resumed by an authorised user. |
| Submission | A validated survey response record tied to a specific instrument version and operational workflow. |
| Coverage | A defined operational measure with an explicit numerator and denominator. Never use it without stating what is covered. |
| Community issue | A category or topic reported through the approved survey instrument, analysed only in aggregate. |
| Intelligence | Deterministic, traceable analysis of field operations and aggregate issue data. Not individual political profiling. |
| Insight | An evidence-backed aggregate statement with source, period, scope, calculation and limitations. |
| Export | A generated reporting artifact; not an alternate master database. |

---

## 18. Final product definition

mapU should become a dependable, privacy-conscious research operations platform in which field execution, data integrity, aggregate analysis, storytelling and reporting are connected by one governed workflow.

Its strength should come from:

- A clear five-role hierarchy and server-enforced scope.
- A controlled, consent-first field workflow.
- Reliable assignment, draft, visit and submission state management.
- A PostgreSQL-backed authoritative record.
- A Python modular backend with a first-class deterministic Intelligence domain.
- Operational dashboards with honest coverage calculations.
- Community-issue analysis that is aggregate, statistically careful and privacy-protective.
- Reports and Excel exports that preserve source, denominator, date range, version and audit trail.
- A high-quality, accessible institutional interface.
- Explicit legal, privacy, security and production gates.

**The intended end state is not “a dashboard with survey forms.” It is a governed end-to-end operating system for constituency-level field research and evidence-backed aggregate community insights.** Build it incrementally, verify every critical invariant, and never trade privacy, correctness or traceability for speed.
