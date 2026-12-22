# mapU — Controlled Internal Rehearsal Operator Acceptance Checklist

**Scope:** Local/internal synthetic-data operational rehearsal ONLY (not live personal data or public production).

## 1. Startup & Readiness
- [ ] Confirm `.env.deploy` exists at repo root and is Git-ignored (`git check-ignore .env.deploy`). Never commit or print `.env.deploy` or `.env.docker`.
- [ ] Start deployment simulation without disturbing unrelated containers:
  ```powershell
  docker compose -f compose.yaml -f compose.deploy.yaml --env-file .env.deploy up -d --wait
  ```
- [ ] Confirm all three mapU containers report `(healthy)`:
  ```powershell
  docker ps --filter "name=mapu"
  ```
- [ ] Verify database revision (`74b6831da0ed`):
  ```powershell
  docker exec mapu-postgres-dev psql -U mapu_dev -d mapu_dev -c "SELECT version_num FROM alembic_version;"
  ```
- [ ] Confirm application liveness & readiness via reverse proxy:
  - `GET http://127.0.0.1:8088/api/health` → `200 {"status":"ok"}`
  - `GET http://127.0.0.1:8088/api/ready` → `200`, `database: ok`; note `qdrant` and `ai_provider` states honestly (`unconfigured` when local keys absent).
  - `GET http://127.0.0.1:8088/api/docs` → `404` (public docs blocked).

## 2. Role & Workflow Walkthrough (Synthetic Accounts Only)
- [ ] **Sign in & Language:** Open `http://127.0.0.1:8088/login`, confirm `English` / `कोंकणी` / `हिन्दी` switching preserves state.
- [ ] **Admin:** Confirm `ADMIN` role, inspect constituencies/booths/users/scopes, inspect metadata-only `/api/v1/audit-events`, verify `/api/v1/ops/metrics`.
- [ ] **Researcher:** Create/preview/publish synthetic questionnaire, inspect Intelligence overview & community issues (confirm small cells stay suppressed under provisional `N=10`), preview report, export 8-sheet XLSX and verify `Historical Context` displays `Unavailable` where Form 20 data is absent.
- [ ] **Coordinator:** Generate synthetic household reference in authorised booth, assign to scoped field worker, verify unrelated booth returns `403`.
- [ ] **Field Worker:** Confirm Visit 1 blocked before consent (`403`), record voluntary consent, complete Visit 1 draft → resume → submit, complete Visit 2 submit, confirm `My Submissions`.
- [ ] **Auditor:** Confirm read-only access to audit events & ops metrics; confirm write attempts return `403`.
- [ ] **GAPPA:** Open persistent GAPPA drawer, confirm current geographic context is shown and unavailable external provider keys display an honest unavailable/degraded state (never fabricated output).

## 3. Backup, Recovery & Restart Verification
- [ ] Create and verify a PostgreSQL backup using disposable restore:
  ```powershell
  .\scripts\backup-postgres.ps1
  ```
- [ ] Confirm SHA-256 digest matches `.sha256` sidecar and disposable `mapu_restore_verify` restored `26` tables at `74b6831da0ed` without touching `mapu_dev`.
- [ ] Reference [backup-recovery-runbook.md](file:///d:/mapU/docs/product/phase-5/backup-recovery-runbook.md) before any recovery action. Never restore directly over an active `mapu_dev`.

## 4. Incident Escalation
- **API 502/503 or unhealthy container:** Inspect `docker logs --tail 100 mapu-api-deploy` (logs are metadata-only; never paste secrets into tickets) and check `mapu-postgres-dev` health.
- **Suspected unauthorized access or data exposure:** Immediately deactivate the affected account via Admin workspace (revokes sessions immediately), capture `/api/v1/audit-events`, and escalate to Security & Privacy Owner.
- **GAPPA budget cap reached (₹350 soft / ₹420 hard):** Do not bypass `ai_monthly_usage`; review `/api/v1/ops/metrics` and wait for Finance/Admin approval.

## 5. Quality Gate & Clean Shutdown
- [ ] Run canonical automated verification:
  ```powershell
  .\scripts\verify-deployment.ps1
  node frontend/scripts/validate-i18n.mjs
  ```
- [ ] Stop only mapU deployment app containers when rehearsal concludes (never run `down -v`, never prune volumes, never stop unrelated containers):
  ```powershell
  docker stop mapu-web-deploy mapu-api-deploy
  ```
