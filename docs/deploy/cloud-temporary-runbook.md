# mapU temporary cloud deployment runbook (Vercel + Railway + Supabase)

Status: prepared locally; cloud steps need account access (see "Actions required").

## Data decision
Dump `backups/mapu_cloud_nopii_*.dump` = full schema + all data EXCEPT `booth_electors` and `cadre_members`
(empty) and `assignments.elector_id` set to NULL. Source Docker DB untouched (32,922 electors / 92 cadre intact).

## 1. Supabase (Mumbai, ap-south-1)
- Use the **Session pooler** connection string (port 5432, IPv4-compatible, works from Railway) with `?sslmode=require`.
- Restore (from a machine with PostgreSQL 17 client tools, or Docker):
  `docker run --rm -v d:\mapU\backups:/b postgres:17-alpine pg_restore --no-owner --no-privileges -d "<SUPABASE_URI>" /b/<nopii dump>`
- Verify: `select version_num from alembic_version` = `c4d5e6f7a8b9`; compare counts (booths 49, users 7, visits 19, assignments 21).
- No PostGIS needed (extensions in source: plpgsql only).

## 2. Railway (service root `apps/api`, Dockerfile)
Variables: `MAPU_ENVIRONMENT=production`, `MAPU_DATABASE_URL=postgresql+psycopg://...?sslmode=require`,
`MAPU_CORS_ORIGIN=https://map.site`, `MAPU_COOKIE_SECURE=true`, `MAPU_COOKIE_SAMESITE=lax`,
`MAPU_MFA_ENCRYPTION_KEY=<existing key>`, `GAPPA_ENABLED=false`, `MAPU_API_WORKERS=2`.
Healthcheck path `/api/health`. Custom domain `api.map.site` (Railway shows the CNAME target).
Port 8000 (set `PORT`/target port 8000). Railway private proxy IPs: set `MAPU_FORWARDED_ALLOW_IPS=*`.

## 3. Vercel (project root `frontend`)
Env (Production): `MAPU_API_ORIGIN=https://api.map.site` (build-time; rewrites `/api/*` => same-origin cookies/CSRF).
Leave `NEXT_PUBLIC_API_URL` unset (client uses `/api/v1`). Domains: `map.site`, `www.map.site` (redirect).
DNS: use exactly the records Vercel/Railway display in their domain panels.

## 4. Before real use
- Replace the 7 synthetic accounts (known test password) with real accounts; do not expose them publicly.
- Enable Supabase PITR/daily backups; Railway/Vercel/Supabase spend alerts.
