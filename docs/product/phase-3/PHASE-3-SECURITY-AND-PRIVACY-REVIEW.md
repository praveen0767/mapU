# Phase 3 Security and Privacy Review

## Implemented Controls

1. **Password Security:** Argon2id (`time_cost=3`, `memory_cost=65536`, `parallelism=4`) via `argon2-cffi`. Constant-time dummy verification when account is absent.
2. **Session & CSRF Protection:** Server-side `user_sessions` table storing SHA-256 hashes of opaque `secrets.token_urlsafe(32)` tokens. HttpOnly `mapu_session` cookie + `mapu_csrf` cookie + `X-CSRF-Token` header verified via `hmac.compare_digest` against `session.csrf_token_hash`.
3. **MFA (TOTP):** `pyotp` with secrets encrypted at rest via `Fernet` (`cryptography`). Unverified sessions receive `403 MFA_REQUIRED` on protected endpoints until `/api/v1/auth/mfa` succeeds and rotates the session.
4. **Rate Limiting:** `auth_rate_limit_events` enforces 5 failed attempts per 15-minute window (`429 RATE_LIMITED`).
5. **RBAC & Geographic Scope:** Deny-by-default permissions (`require_permission`) + hierarchical booth/constituency scope resolution (`get_authorized_booth_ids`, `assert_booth_in_scope`).
6. **Data Minimization & Prohibited Capabilities:** `household_references` stores only `booth_id`, `reference_code` (`HH-*`), `status`, and `is_synthetic`. No voter names, phone numbers, addresses, electoral-roll IDs, or political preference scores exist anywhere in the schema or API.
7. **Consent-First Enforcement:** Backend enforces `ConsentDisposition(outcome='granted')` before Visit 1 creation. Declining records zero `Visit` or `Response` rows.
8. **Audit Trail:** `audit_events` records actor, action, target type/ID, outcome, request ID, and timestamp—never passwords, cookies, tokens, or survey answers.

## Remaining Non-Technical Gates

- Qualified Indian Counsel review (DPDP Act 2023, DPDP Rules 2025, CERT-In, ECI).
- Privacy Owner approval of retention schedule and production consent text.
