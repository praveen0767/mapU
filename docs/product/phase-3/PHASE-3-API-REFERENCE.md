# Phase 3 API Reference

Base prefix: `/api/v1` (health/readiness remain at `/api/health`, `/api/ready`).  
Authentication: HttpOnly cookie `mapu_session` + CSRF header `X-CSRF-Token` matching `mapu_csrf` cookie on `POST`, `PUT`, `PATCH`, `DELETE`.  
Error format: `{"code": "...", "message": "...", "requestId": "...", "details": ...}`.

## Identity & Users
- `POST /api/v1/auth/login` — Authenticate with email + password; sets session + CSRF cookies.
- `POST /api/v1/auth/mfa` — Verify TOTP code and rotate pending session to verified.
- `POST /api/v1/auth/mfa/enroll` — Generate TOTP provisioning URI for current user.
- `POST /api/v1/auth/mfa/confirm` — Confirm TOTP code to enable MFA.
- `GET /api/v1/auth/session` — Return current session & principal context.
- `POST /api/v1/auth/logout` — Revoke current session and clear cookies.
- `DELETE /api/v1/auth/sessions` — Revoke all sessions for current user.
- `POST /api/v1/auth/change-password` — Change own password and revoke other sessions.
- `GET /api/v1/users`, `POST /api/v1/users`, `PATCH /api/v1/users/{id}`, `POST /api/v1/users/{id}/activate`, `POST /api/v1/users/{id}/deactivate`, `POST /api/v1/users/{id}/reset-password` — Admin user lifecycle.

## Access Control & Organisation
- `GET /api/v1/access/me`, `GET /api/v1/access/roles`
- `GET/POST /api/v1/users/{id}/roles`, `DELETE /api/v1/users/{id}/roles/{role_code}`
- `GET/POST /api/v1/users/{id}/scopes`, `DELETE /api/v1/users/{id}/scopes/{scope_id}`
- `GET/POST /api/v1/constituencies`, `PATCH /api/v1/constituencies/{id}`
- `GET/POST /api/v1/booths`, `GET/PATCH /api/v1/booths/{id}`

## Questionnaires
- `GET /api/v1/questionnaires`, `GET /api/v1/questionnaires/active`, `GET /api/v1/questionnaires/{id}`
- `POST /api/v1/questionnaires`, `PUT /api/v1/questionnaires/{id}` (drafts only)
- `POST /api/v1/questionnaires/{id}/validate`, `POST /api/v1/questionnaires/{id}/submit-review`, `POST /api/v1/questionnaires/{id}/publish`, `POST /api/v1/questionnaires/{id}/clone`

## References, Assignments & Consent
- `GET/POST /api/v1/references`, `PATCH /api/v1/references/{id}`
- `GET/POST /api/v1/assignments`, `POST /api/v1/assignments/{id}/reassign`, `GET /api/v1/assignments/field-workers`
- `GET /api/v1/me/assignments`
- `GET /api/v1/consent/active`, `POST /api/v1/consent/record`

## Visits & Submissions
- `POST /api/v1/visits/start`, `GET /api/v1/visits/{id}`, `PUT /api/v1/visits/{id}/draft`, `POST /api/v1/visits/{id}/submit`
- `GET /api/v1/me/submissions`, `GET /api/v1/submissions`

## Audit
- `GET /api/v1/audit-events` (Auditor/Admin read-only; query itself audited)
