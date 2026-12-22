# Phase 3 Requirement Traceability Matrix

| Requirement | Status | Evidence |
|---|---|---|
| FR-001 Authentication (Argon2id, sessions, cookies, CSRF, MFA, rate limit) | PASS | `apps/api/src/mapu_api/core/security.py`, `modules/identity/*`, `tests/test_identity_and_authz.py` |
| FR-002 User/role administration & deactivation revocation | PASS | `modules/identity/router.py`, `modules/access_control/router.py`, `test_login_csrf_logout_and_deactivation_revocation` |
| FR-003 Geography registry (Constituencies & Booths) | PASS | `modules/organisation/router.py`, `test_core_schema.py`, `test_geographic_scope_and_role_authorization_matrix` |
| FR-004 Household references (random non-semantic, zero PII) | PASS | `modules/assignments/models.py`, `modules/assignments/service.py`, `test_end_to_end_two_visit_and_refusal_workflows` |
| FR-005 Assignments & reassignment within booth scope | PASS | `modules/assignments/router.py`, `uq_assignments_active_ref`, `test_end_to_end_two_visit_and_refusal_workflows` |
| FR-006 Questionnaire versioning & immutability | PASS | `modules/questionnaires/*`, `test_questionnaire_validation_and_immutability` |
| FR-007 Voluntary consent & zero-response refusal path | PASS | `modules/consent/*`, `test_end_to_end_two_visit_and_refusal_workflows` |
| FR-008 Two-visit lifecycle (Visit 1 -> Visit 2) | PASS | `modules/surveys/service.py`, `uq_visits_ref_number`, `test_end_to_end_two_visit_and_refusal_workflows` |
| FR-009 Drafts, resume & optimistic concurrency | PASS | `save_visit_draft`, `version_lock`, `test_end_to_end_two_visit_and_refusal_workflows` |
| FR-010 Response validation & idempotent submission | PASS | `_validate_and_apply_answers`, `submit_visit`, `Idempotency-Key` |
| FR-011 My Submissions & scoped operational metadata | PASS | `GET /api/v1/me/submissions`, `GET /api/v1/submissions` |
| FR-016 Auditability (metadata-only, Auditor read-only) | PASS | `modules/audit/*`, `test_geographic_scope_and_role_authorization_matrix` |
| Frontend MVP role-based screens & branding | PARTIAL | `tsc -b && vite build` passes; Playwright UI automation not yet added |
| Phase 4 Intelligence / Analytics / Exports (FR-012..015) | NOT STARTED | Intentionally deferred to Phase 4 per strict phase boundaries |
| Production legal/counsel & owner approvals | BLOCKED | Pending Qualified Indian Counsel and owner sign-offs |
