# mapU — PostgreSQL Backup & Recovery Runbook (Local Development & Pilot Prep)

**Scope:** Local PostgreSQL 17 container (`mapu-postgres-dev`, database `mapu_dev`, persistent volume `mapu_mapu_postgres_dev`).  
**Safety Policy:** Never restore directly over an active `mapu_dev` database during routine drills. Never run `docker compose down -v`, `docker volume prune`, or modify legacy SQLite files.

## 1. Create & Verify a PostgreSQL Backup

Run the automated backup and disposable-restore verification script from repository root:

```powershell
.\scripts\backup-postgres.ps1
```

This script performs:
1. Checks `mapu-postgres-dev` is `running healthy`.
2. Creates a timestamped PostgreSQL custom-format dump (`pg_dump -Fc`) in Git-ignored `backups/postgres/mapu_dev_<UTC>.dump`.
3. Writes `<dump>.sha256` and verifies the SHA-256 digest before restore testing.
4. Creates a disposable verification database (`mapu_restore_verify`), runs `pg_restore --no-owner --exit-on-error`, confirms `>= 26` public tables and `alembic_version`, and drops **only** `mapu_restore_verify`.

## 2. Manual Checksum Verification

Before any recovery operation, independently confirm the dump integrity:

```powershell
$dump = "backups\postgres\mapu_dev_<UTC>.dump"
Get-Content "$dump.sha256"
(Get-FileHash -LiteralPath $dump -Algorithm SHA256).Hash.ToLowerInvariant()
```

Abort immediately if the two SHA-256 hashes do not match.

## 3. Disposable Restore & Alembic Revision Verification

To inspect a specific historical backup without touching `mapu_dev`:

```powershell
$dump = "backups\postgres\mapu_dev_<UTC>.dump"
docker exec mapu-postgres-dev psql -U mapu_dev -d postgres -c "DROP DATABASE IF EXISTS mapu_restore_verify;"
docker exec mapu-postgres-dev psql -U mapu_dev -d postgres -c "CREATE DATABASE mapu_restore_verify OWNER mapu_dev;"
docker cp $dump mapu-postgres-dev:/tmp/verify.dump
docker exec mapu-postgres-dev pg_restore -U mapu_dev -d mapu_restore_verify --no-owner --exit-on-error /tmp/verify.dump
docker exec mapu-postgres-dev psql -U mapu_dev -d mapu_restore_verify -c "SELECT version_num FROM alembic_version;"
docker exec mapu-postgres-dev psql -U mapu_dev -d mapu_restore_verify -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';"
docker exec mapu-postgres-dev rm -f /tmp/verify.dump
docker exec mapu-postgres-dev psql -U mapu_dev -d postgres -c "DROP DATABASE IF EXISTS mapu_restore_verify;"
```

Confirm `alembic_version` matches the expected application head (`74b6831da0ed`).

## 4. Controlled Local Deployment Recovery (Disaster Only)

Only execute after confirming (a) a fresh pre-recovery safety dump has been taken, (b) the target dump passed Sections 2 & 3, and (c) API workers are stopped so no active connections write during recovery:

1. Stop only the mapU API container (`docker stop mapu-api-deploy`); never stop unrelated containers.
2. Restore into a **staging database** (`mapu_recovery_candidate`) first and verify row counts and `alembic_version`.
3. Only after verification, terminate idle sessions on `mapu_dev`, rename `mapu_dev` → `mapu_dev_pre_recovery_<UTC>`, and rename `mapu_recovery_candidate` → `mapu_dev`.
4. Start `mapu-api-deploy` and run `.\scripts\verify-deployment.ps1`.
5. Retain `mapu_dev_pre_recovery_<UTC>` until operators confirm application integrity.

## 5. Retention Recommendation (Pending Data Owner Sign-Off)

- **Local development:** Retain latest 5 verified dumps in Git-ignored `backups/postgres/`.
- **Future staging/pilot:** Automated daily `pg_dump -Fc` retained for 14 days + weekly snapshots retained for 4 weeks in encrypted, access-controlled object storage with quarterly automated restore drills.
