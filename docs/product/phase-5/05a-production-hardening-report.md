# Phase 5A — Production Hardening, Security & Reliability Report

**Date:** 2026-12-20  
**Branch:** `feature/phase-2a-foundation`  
**Environment:** Local development (`PostgreSQL 17.12` on `127.0.0.1:5433`, FastAPI on `127.0.0.1:8010`, Vite on `5173`), synthetic data only.

## 1. Hardening Verification Matrix

| Area | Status | Concrete Evidence |
|---|---|---|
| Authentication & Session Revocation | **PASS** | Argon2id (`argon2-cffi`), HttpOnly `mapu_session`, double-submit + server-bound `X-CSRF-Token`, TOTP MFA (`pyotp` + Fernet), 5-attempt login rate limiting, immediate session revocation on deactivation (`test_deactivation_immediately_revokes_active_session_and_gappa_daily_rate_limit`). |
| Five-Role RBAC & Geographic Scope | **PASS** | `ADMIN`, `RESEARCHER`, `COORDINATOR`, `FIELD_WORKER`, `AUDITOR` enforced server-side on all Phase 3/4A/4C/4D routes; cross-booth and cross-constituency access returns `403`. |
| Application Security Headers & Limits | **PASS** | `main.py` enforces `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, API `Content-Security-Policy: default-src 'none'`, `Cache-Control: no-store` on `/api/v1/*`, and `413 PAYLOAD_TOO_LARGE` above 1 MiB (`test_security_headers_and_request_size_limit`). |
| Database Reliability & Pooling | **PASS** | `core/database.py` configures `pool_size=10`, `max_overflow=10`, `pool_timeout=15`, `pool_recycle=1800`, `pool_pre_ping=True`, `statement_timeout=15000ms`, and rollback-on-error in `get_db()`. |
| GAPPA Reliability, Budget & Safety | **PASS** | Bounded 2-attempt transient retry in `SarvamTokenFactoryAdapter`; DB-backed daily per-user limit (`429 GAPPA_RATE_LIMITED`); concurrent PostgreSQL `SELECT ... FOR UPDATE` budget test (`test_concurrent_budget_reservations_cannot_overspend_hard_limit`: 8 concurrent ₹100 threads under ₹420 limit → exactly 4 succeed, total ₹400 ≤ ₹420); prompt-injection & voter-profiling blocking verified. |
| Global Multilingual Reliability | **PASS** | `node frontend/scripts/validate-i18n.mjs` passes with `en=86`, `kok=86`, `hi=86` keys (100% parity, `fallback_leakage=0`). Human-reviewable Konkani fixtures; no certification claimed. |
| Backup & Disposable Restore Drill | **PASS** | `.\scripts\backup-postgres.ps1` created `backups/postgres/mapu_dev_20261220-103722Z.dump` (72,370 bytes, SHA-256 `2e9592bcffe5ccc02f5a0678e5ef4822af0850ab60307915c25244ae71c83a29`), verified checksum, restored into disposable `mapu_restore_verify` (`26` public tables, `alembic_version=74b6831da0ed`), and dropped only the disposable DB (`mapu_dev` untouched). |
| Observability & Secret Redaction | **PASS** | `X-Request-ID`, `X-Process-Time-Ms`, and metadata-only JSON access logs (`method`, `path`, `status_code`, `latency_ms`) with zero query strings, cookies, tokens, or raw survey answers logged. |
| Bounded Synthetic Latency | **PASS** | `test_bounded_synthetic_latency_benchmark` executed 5 iterations of combined Intelligence overview + 8-sheet XLSX export + GAPPA chat (< 2,000 ms/iteration locally; not a claim of large-scale production capacity). |
| Phase 4C Live Browser Download | **BLOCKED** | Authenticated HTTP XLSX export & `openpyxl` 8-sheet inspection **PASS**; interactive Chrome DevTools check blocked by host `DevToolsActivePort` ENOENT. |
| Phase 4D Live External AI / Qdrant | **BLOCKED** | Mocked provider + live deterministic tool execution **PASS**; live `SARVAM_API_KEY`, `Sarvam Translate`, and `QDRANT_URL` connectivity blocked pending external credentials/configuration. |
| Production Legal & Privacy Sign-off | **BLOCKED** | Qualified Indian Counsel review and Privacy Owner sign-off on provisional `N=10` threshold remain pending. |

## 2. Backup & Recovery Procedure

- **Create & verify backup:** `.\scripts\backup-postgres.ps1`
- **Recommended retention (local/pilot proposal pending Data Owner sign-off):** 14 daily dumps + 4 weekly dumps stored in encrypted, access-controlled storage; quarterly restore rehearsal into an isolated database.

## 3. Production Readiness Assessment

**Assessment: NOT READY FOR LIVE PRODUCTION / REAL DATA** — Technical hardening for local synthetic development is **PASS**, while external AI credentials, Mandrem Form 20 booth-level extraction, Privacy Owner approval of `N=10`, and independent Indian legal counsel sign-off remain **BLOCKED**.
