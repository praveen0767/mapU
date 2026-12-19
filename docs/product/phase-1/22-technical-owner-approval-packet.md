# 22 — Technical Owner approval packet

Recommendation C is not accepted until signed. Review impact and conditions.

| ID | Decision proposal | Rationale and migration impact | Status |
|---|---|---|---|
| TA-01 Architecture | C: React/Vite + modular Express + PostgreSQL | Highest frontend reuse; moderate API/backend adaptation; temporary migration complexity; PostgreSQL transactions/constraints improve multiuser integrity. A lowest effort but SQLite and current security debt remain. B strongest framework conventions but unnecessary rewrite cost unless team experience supports it. | PENDING |
| TA-02 Frontend | Retain pages/routes/components after privacy/accessibility review | Avoid rewrite; change blue layout, localStorage bearer token and PII UI as required; preserve route contracts via versioned adapter | PENDING |
| TA-03 Backend | Keep Express initially, define module/service boundaries; reconsider NestJS only with rationale | Existing routes/services reusable selectively; avoid immediate framework rewrite. Need object-level authorization and module tests | PENDING |
| TA-04 Database | Adopt PostgreSQL after backup/data decision; no direct conversion | Strong concurrency and constraints; migrate using reviewed SQL and crosswalk; no dual writes | PENDING |
| TA-05 ORM | Drizzle + reviewed SQL migrations proposed | Explicit SQL visibility; team must validate expertise and migration/rollback workflow | PENDING |
| TA-06 Authentication | Server sessions, HttpOnly/Secure/SameSite, CSRF, MFA privileged | Replaces stateless JWT/localStorage; client and logout contracts change; session store/expiry/revocation required | PENDING |
| TA-07 Authorization | Five roles + object/assignment scope in every service/query; optional RLS | Route/UI guards insufficient; requires negative cross-user tests | PENDING |
| TA-08 QA | Vitest/RTL, Supertest, Playwright, k6; migration/restore checks | Existing API tests are reusable after contract review; no tests run in Phase 1 | PENDING |
| TA-09 Deployment | AWS ECS/RDS/S3 Mumbai proposal subject to cost/legal approval | Private networks, secrets, observability, backup and recovery required; budget quote pending | PENDING |
| TA-10 Repository | Owner-managed Git baseline before code change | Current directory lacks `.git`; no baseline/ownership metadata | PENDING |
| TA-11 Legacy data | Preserve both SQLite files; owner selects disposition; redacted-copy rehearsal | Counts differ, data authority unknown; no PII import by default; backup and restore proof precede migration | PENDING |

Technical Owner __________________ Signature __________ Date ________ Chosen architecture ___ Conditions __________
