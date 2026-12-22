# Phase 3 Handover

## Exact Local Startup Commands

1. **Start PostgreSQL (Docker):**
   ```powershell
   docker compose --env-file .env.docker up -d postgres
   ```
2. **Apply Alembic migrations (if needed):**
   ```powershell
   foreach ($line in Get-Content .env.docker) { if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') { [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process') } }
   Push-Location apps/api
   uv run alembic --config alembic.ini upgrade head
   Pop-Location
   ```
3. **Seed synthetic development accounts (optional, local dev only):**
   ```powershell
   foreach ($line in Get-Content .env.docker) { if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') { [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process') } }
   uv run --project apps/api python -m mapu_api.seed_synthetic
   ```
   Synthetic accounts (password `MapuSynthetic!2026`):
   - `admin@mapu.synthetic.invalid`
   - `researcher@mapu.synthetic.invalid`
   - `coordinator@mapu.synthetic.invalid`
   - `fieldworker@mapu.synthetic.invalid`
   - `auditor@mapu.synthetic.invalid`
4. **Start FastAPI Backend:**
   ```powershell
   .\scripts\dev-api.ps1
   ```
5. **Start React + Vite Frontend:**
   ```powershell
   npm --prefix frontend run dev
   ```
   Open `http://localhost:5173`.

## Exact Verification Commands
```powershell
foreach ($line in Get-Content .env.docker) { if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') { [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process') } }
uv run --project apps/api pytest -v
uv run --project apps/api ruff check apps/api
uv run --project apps/api ruff format --check apps/api
Push-Location apps/api; uv run alembic --config alembic.ini current; uv run alembic --config alembic.ini check; Pop-Location
npm --prefix frontend run build
```
