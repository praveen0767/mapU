$ErrorActionPreference = 'Stop'

$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$envFile = Join-Path $repo '.env.docker'
$apiDir = Join-Path $repo 'apps/api'
$savedVirtualEnv = $env:VIRTUAL_ENV
$savedLocation = Get-Location
$failures = [System.Collections.Generic.List[string]]::new()

function Invoke-Check([string]$Name, [scriptblock]$Action) {
    Write-Host "`n== $Name =="
    try {
        & $Action
        if ($LASTEXITCODE -ne $null -and $LASTEXITCODE -ne 0) {
            throw "Command exited with code $LASTEXITCODE"
        }
        Write-Host "PASS: $Name"
    } catch {
        $failures.Add("$Name`: $($_.Exception.Message)")
        Write-Host "FAIL: $Name"
    }
}

try {
    if (-not (Test-Path -LiteralPath $envFile -PathType Leaf)) {
        throw 'Missing root .env.docker.'
    }
    $ignoreResult = & git -C $repo check-ignore --quiet -- .env.docker
    if ($LASTEXITCODE -ne 0) { throw '.env.docker is not ignored by Git.' }
    $tracked = & git -C $repo ls-files --error-unmatch -- .env.docker 2>$null
    if ($LASTEXITCODE -eq 0) { throw '.env.docker is tracked by Git.' }

    foreach ($line in Get-Content -LiteralPath $envFile) {
        if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
            [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
        }
    }
    if ([string]::IsNullOrWhiteSpace($env:MAPU_DATABASE_URL)) {
        throw 'MAPU_DATABASE_URL was not loaded from .env.docker.'
    }
    Write-Host 'PASS: local environment loaded; secrets hidden and .env.docker ignored/untracked.'

    $containerState = & docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' mapu-postgres-dev 2>$null
    if ($LASTEXITCODE -ne 0 -or $containerState -ne 'running healthy') {
        throw "PostgreSQL container must be running and healthy (observed: $containerState)."
    }
    Write-Host 'PASS: mapu-postgres-dev is running and healthy.'

    if ($savedVirtualEnv -and -not $savedVirtualEnv.StartsWith($apiDir, [StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item Env:VIRTUAL_ENV -ErrorAction SilentlyContinue
        Write-Host 'Cleared incompatible inherited VIRTUAL_ENV for uv commands.'
    }
    Push-Location $repo
    Invoke-Check 'PostgreSQL integration and API tests' {
        $pytestOutput = & uv run --project apps/api pytest -v 2>&1
        $pytestOutput | ForEach-Object { Write-Host $_ }
        if ($LASTEXITCODE -ne 0) { throw "pytest exited with code $LASTEXITCODE" }
        $summary = ($pytestOutput | Out-String)
        if ($summary -notmatch '\b\d+ passed\b' -or $summary -match '\b[1-9]\d* skipped\b|\b[1-9]\d* failed\b') {
            throw 'Expected all collected tests to pass with zero skips and zero failures.'
        }
    }
    Invoke-Check 'Ruff check' {
        & uv run --project apps/api ruff check apps/api
        if ($LASTEXITCODE -ne 0) { throw "ruff check exited with code $LASTEXITCODE" }
    }
    Invoke-Check 'Ruff format check' {
        & uv run --project apps/api ruff format --check apps/api
        if ($LASTEXITCODE -ne 0) { throw "ruff format exited with code $LASTEXITCODE" }
    }

    Push-Location $apiDir
    Invoke-Check 'Alembic current' {
        $currentOutput = & uv run alembic --config (Join-Path $apiDir 'alembic.ini') current 2>&1
        $currentOutput | ForEach-Object { Write-Host $_ }
        if ($LASTEXITCODE -ne 0) { throw "alembic current exited with code $LASTEXITCODE" }
        if (($currentOutput | Out-String) -notmatch 'e1f2a3b4c5d6 \(head\)') {
            throw 'Expected revision e1f2a3b4c5d6 at head.'
        }
    }
    Invoke-Check 'Alembic history' {
        & uv run alembic --config (Join-Path $apiDir 'alembic.ini') history
        if ($LASTEXITCODE -ne 0) { throw "alembic history exited with code $LASTEXITCODE" }
    }
    Invoke-Check 'Alembic model drift check' {
        $alembicOutput = & uv run alembic --config (Join-Path $apiDir 'alembic.ini') check 2>&1
        $alembicOutput | ForEach-Object { Write-Host $_ }
        if ($LASTEXITCODE -ne 0) { throw "alembic check exited with code $LASTEXITCODE" }
        if (($alembicOutput -join "`n") -notmatch 'No new upgrade operations detected') {
            throw 'Alembic did not confirm that there are no new upgrade operations.'
        }
    }
    Pop-Location

    Invoke-Check 'PostgreSQL schema inventory' {
        $inventory = @'
from sqlalchemy import create_engine, text
import os, sys
expected = {
    "ai_monthly_usage", "alembic_version", "assignments", "audit_events",
    "auth_rate_limit_events", "booth_daily_assignments", "booth_election_results",
    "booth_electors", "booth_geospatial_metadata", "booths",
    "cadre_members", "consent_dispositions", "consent_versions", "constituencies",
    "constituency_elector_summaries", "constituency_geospatial_metadata",
    "election_events", "household_references",
    "import_batches", "permissions",
    "question_options", "questions", "research_summaries",
    "response_selected_options", "responses",
    "role_permissions", "roles", "survey_versions", "user_geographic_scopes",
    "user_mfa", "user_roles", "user_sessions", "users",
    "visit_evidence_photos", "visits",
}
engine = create_engine(os.environ["MAPU_DATABASE_URL"])
with engine.connect() as connection:
    actual = set(connection.execute(text("select table_name from information_schema.tables where table_schema='public'")).scalars())
engine.dispose()
print("Public tables:", ", ".join(sorted(actual)))
unexpected = actual - expected
missing = expected - actual
if unexpected or missing:
    print("Unexpected:", sorted(unexpected), "Missing:", sorted(missing))
    sys.exit(1)
print("PASS: exactly the expected schema tables are present.")
'@
        $inventory | & uv run --project apps/api python -
        if ($LASTEXITCODE -ne 0) { throw "schema inventory exited with code $LASTEXITCODE" }
    }
} catch {
    $failures.Add($_.Exception.Message)
} finally {
    while ((Get-Location).Path -ne $savedLocation.Path) { Pop-Location }
    if ($null -eq $savedVirtualEnv) {
        Remove-Item Env:VIRTUAL_ENV -ErrorAction SilentlyContinue
    } else {
        $env:VIRTUAL_ENV = $savedVirtualEnv
    }
}

if ($failures.Count -gt 0) {
    Write-Error ("Verification failed: " + ($failures -join '; '))
    exit 1
}
Write-Host "`nAll API foundation verification checks passed."
exit 0
