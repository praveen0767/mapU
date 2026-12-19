# 10 — QA and acceptance strategy

Design only; no tests run or passed. P0 release suite covers login/MFA/revocation; every role and cross-object denial; assignment boundaries; survey render; required/invalid options; refusal creates zero response rows; draft/resume/version conflict; V2 gate; duplicate and concurrent submission; transaction rollback; aggregate denominators/suppression; export permission/expiry; audit completeness; keyboard/contrast/mobile; weak-network retry; encrypted backup/restore rehearsal.

| Requirement | Module/API | Data | Acceptance test |
|---|---|---|---|
| FR-001/002 | Auth/User `/auth/*`, `/users` | users/sessions/roles | AT-01 MFA, invalid login, revoke, guard |
| FR-003–005 | Booth/Reference/Assignment | booths/refs/assignments | AT-02 cross-scope denial |
| FR-006 | Survey `/surveys` | versions/questions/options | AT-03 published immutability |
| FR-007–010 | Visit `/visits/*` | visits/consent/responses | AT-04 refusal, validation, sequence, race, rollback |
| FR-011 | Visit `/me/submissions` | visits | AT-05 own history only |
| FR-012/013/015 | Analytics | visits/responses/historical source | AT-06 denominator/date/suppression |
| FR-014 | Export `/exports` | export_records | AT-07 authorization/expiry/audit |
| FR-016 | Audit `/audit-events` | audit_events | AT-08 completeness and payload exclusion |

Target tools: Vitest/RTL, Supertest, Playwright, k6, plus assistive-tech review. Tests require implementation.
