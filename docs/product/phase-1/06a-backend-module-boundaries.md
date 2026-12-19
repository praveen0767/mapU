# 06a — Backend module boundaries

| Module | Owns / services / controller | Depends on; authorization and failures |
|---|---|---|
| Authentication | sessions, credentials, MFA, revocation | users; rate limits, generic failures |
| User Management | users, roles, status | Auth, Audit; Admin; conflict/last-admin guard |
| Constituency | constituency records | policy; Admin write, scoped read |
| Booth Management | booth registry/boundaries | Constituency; Admin write, scoped read |
| Household Reference | random refs | Booth; Admin CRUD, assigned scoped read; no PII |
| Assignment | effective assignment history | User, Reference; Admin assign; overlap/conflict |
| Survey Management | version/question/options | Auth, Audit; Admin draft/publish; immutable published version |
| Visit Management | lifecycle/consent/slot | Assignment, Survey, Response, Audit; Coordinator own scope; sequence/conflict |
| Response Management | validated structured answers | Visit, Survey; Coordinator own draft; never general raw-read endpoint |
| Aggregate Analytics | privacy-safe projections | Visit/Response read port; Admin/Researcher scoped; suppress small cells |
| Export | export jobs/artifacts | Analytics, Audit; Admin; expiry/storage failure |
| Audit | append-only metadata | all modules via narrow event port; Auditor scoped; storage failure blocks sensitive action |
| System Administration | health/config/retention | Auth/Audit; Admin config, Auditor health; safe degraded state |

Dependencies flow toward domain interfaces; no module imports another module's repositories. Cross-module work uses application services or narrow read ports; transaction boundary for visit+response is Visit module. Events are in-process/domain records initially, persisted transactionally; no message broker. Sensitive failures fail closed; audit event and business change should share transaction where feasible.
