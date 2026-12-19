# 07 — API contract (proposed)

Base `/api/v1`, HTTPS JSON, session cookie + CSRF on mutations, UUID IDs, `Idempotency-Key` on submission/export. Errors `{code,message,requestId}`. Lists `limit` default 25 max 100 plus cursor. Auth baseline 5 attempts/15 min with tuning. Every object lookup also checks assignment/geographic scope.

| Methods and path | Roles | Contract |
|---|---|---|
| POST `/auth/login`, POST `/auth/mfa`, POST `/auth/logout`, GET `/auth/session`, DELETE `/auth/sessions` | all/self | generic invalid login, MFA challenge, revocation |
| GET/POST `/users`, PATCH `/users/{id}`, POST `/users/{id}/deactivate` | Admin | paginated; audit; duplicate 409 |
| GET `/constituency`, GET `/booths`, GET `/booths/{id}` | Admin/Researcher scoped | authorized booth scope only |
| POST `/assignments`, GET `/me/assignments` | Admin/Coordinator/Field Worker | effective interval, conflict on overlap |
| GET `/surveys/active`, POST `/visits/drafts`, PUT `/visits/{id}/draft`, POST `/visits/{id}/submit`, GET `/me/submissions` | Coordinator | consent, assignment, version, required-answer validation; conflict on duplicate/sequence |
| CRUD `/admin/survey-versions/{id}`, `/questions`, `/assignments` | Admin | published version immutable; audit |
| GET `/analytics/coverage`, GET `/analytics/issues` | Admin/Researcher scoped | date, booth, denominator, sample, suppression |
| POST `/exports`, GET `/exports/{id}`, GET `/exports/{id}/download` | Admin | aggregate only, expiring link, audit |
| GET `/audit-events` | Auditor/Admin scoped | metadata only, paginated |

Example draft: `{"referenceId":"uuid","visitNumber":1,"consent":"given","surveyVersionId":"uuid","answers":[{"questionId":"uuid","optionIds":["uuid"]}]}`. Submit returns `{visitId,status,visitNumber,submittedAt,receipt}`. Refusal endpoint accepts only reference/slot/outcome, writes no visit or response rows; decision on retaining attempt count is pending. No API exposes named households or individual profiles. OpenAPI generation is Phase 2.

## Contracts required by traceability

- `GET /references?boothId=&status=&cursor=` (Admin; Coordinator sees assigned references through `/me/assignments`), `POST /references` (Admin: random code and booth), `PATCH /references/{id}` (Admin: status/booth only with assignment safeguards). No name/address/contact fields.
- `POST /visits/decline` accepts `{referenceId,visitNumber,consentVersionId,outcome:"declined"}` only. It stores no answer or visit response; whether a minimized operational attempt counter is retained is pending Product/Privacy approval. Return generic acknowledgment.
- `GET /analytics/historical` is deferred until a source and owner are approved; no endpoint is exposed in MVP until then.
- Session storage is server-side and opaque cookie; `/auth/session` describes current principal; logout/revocation invalidates server session.
