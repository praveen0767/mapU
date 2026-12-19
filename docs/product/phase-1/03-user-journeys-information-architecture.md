# 03 — Journeys and information architecture

## Sitemap

- Shared: Login, MFA, session expired, access denied.
- Coordinator: New Survey → Assigned References → Prior visit status → Consent → Form → Draft/resume → Confirmation → My Submissions.
- Admin: Executive Dashboard → Constituency → Booth Coverage / References → Assignments / Coordinators → Questionnaire Versions → Aggregate Insights → Reports and Exports → Settings/Audit.
- Researcher: Authorized aggregate workspace → coverage → issue summaries → approved historical context.
- Field Worker: Assigned activities → permitted operational status update → confirmation.
- Auditor: System health → filtered audit metadata → event detail without survey content.

## Coordinator flow

```mermaid
flowchart TD
 L[Login] --> M{MFA if required}
 M --> H[Assigned survey workflow]
 H --> R[Select random reference]
 R --> P[Previous visit status]
 P -->|Visit 1 / eligible Visit 2| C[Explain purpose and ask consent]
 C -->|Refusal| N[Thank respondent; record no answers]
 C -->|Consent| Q[Structured questions]
 Q --> V{Valid so far?}
 V -->|No| E[Field errors; retain draft]
 V -->|Yes| D[Save draft or submit]
 D -->|Draft| Q
 D -->|Submit| T[Atomic validation and submission]
 T -->|Conflict / network failure| E
 T -->|Success| F[Confirmation and next eligible task]
```

Admin flow: Login/MFA → aggregate dashboard → booth/coverage drilldown → questionnaire and assignment administration → aggregate reports/export. Researcher sees only explicitly authorized aggregate scopes. Field worker updates limited coverage activity, never survey answers. Auditor investigates event metadata, with access itself logged.

Page inventory: login/MFA; coordinator new survey, reference picker, form, drafts, submissions, confirmation; dashboard; booth overview; reference management; coordinator/user management; survey editor/version history; analytics; report/export; researcher workspace; field worker workspace; auditor workspace; settings; denied/error states.

Every page supports loading skeleton, meaningful empty state, retryable error, expired session, and explicit permission-denied state. Avoid leaking whether an inaccessible reference exists (404 for out-of-scope objects). On slow links, preserve a local pending draft only after approved device-risk decision and clearly show sync status.
