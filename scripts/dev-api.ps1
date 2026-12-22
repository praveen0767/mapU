$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$envFile = Join-Path $repo '.env.docker'
if (-not (Test-Path -LiteralPath $envFile)) { throw 'Missing ignored local .env.docker configuration.' }
foreach ($line in Get-Content -LiteralPath $envFile) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
    }
}
if (-not $env:MAPU_DATABASE_URL) { throw 'MAPU_DATABASE_URL is missing from local Docker configuration.' }
& docker exec mapu-postgres-dev pg_isready -U mapu_dev -d mapu_dev *> $null
if ($LASTEXITCODE -ne 0) { throw 'Local PostgreSQL is not ready. Start it with: docker compose --env-file .env.docker up -d postgres' }
Push-Location (Join-Path $repo 'apps/api')
try { uv run uvicorn mapu_api.main:app --reload --app-dir src --host 127.0.0.1 --port 8010 }
finally { Pop-Location }
