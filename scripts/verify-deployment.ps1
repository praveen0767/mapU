$ErrorActionPreference = 'Stop'

$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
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
    Push-Location $repo

    # 1. Verify secret hygiene for .env.deploy if present
    Invoke-Check 'Deployment environment secret hygiene' {
        $deployEnv = Join-Path $repo '.env.deploy'
        $exampleEnv = Join-Path $repo 'deploy/.env.deploy.example'
        if (-not (Test-Path -LiteralPath $exampleEnv -PathType Leaf)) {
            throw 'Missing deploy/.env.deploy.example template.'
        }
        if (Test-Path -LiteralPath $deployEnv -PathType Leaf) {
            & git -C $repo check-ignore --quiet -- .env.deploy
            if ($LASTEXITCODE -ne 0) { throw '.env.deploy is not ignored by Git.' }
            & git -C $repo ls-files --error-unmatch -- .env.deploy 2>$null
            if ($LASTEXITCODE -eq 0) { throw '.env.deploy is tracked by Git.' }
            $global:LASTEXITCODE = 0
            Write-Host 'Verified .env.deploy is present, Git-ignored, and untracked.'
        } else {
            Write-Host 'Note: local .env.deploy not created yet; validating against deploy/.env.deploy.example.'
        }
    }

    # 2. Validate Docker Compose deployment configuration
    Invoke-Check 'Docker Compose deployment config validation' {
        $composeEnv = if (Test-Path -LiteralPath (Join-Path $repo '.env.deploy')) { '.env.deploy' } else { 'deploy/.env.deploy.example' }
        & docker compose -f compose.deploy.yaml --env-file $composeEnv config -q
        if ($LASTEXITCODE -ne 0) { throw "compose.deploy.yaml validation failed (exit $LASTEXITCODE)." }
        & docker compose -f compose.deploy.yaml --env-file $composeEnv --profile qdrant config -q
        if ($LASTEXITCODE -ne 0) { throw "compose.deploy.yaml (qdrant profile) validation failed (exit $LASTEXITCODE)." }
    }

    # 3. Build API production container image
    Invoke-Check 'API production Docker image build' {
        & docker build -f apps/api/Dockerfile -t mapu-api:local apps/api
        if ($LASTEXITCODE -ne 0) { throw "API image build failed (exit $LASTEXITCODE)." }
    }

    # 4. Build Next.js standalone frontend production container image
    Invoke-Check 'Next.js Frontend production Docker image build' {
        & docker build -f frontend/Dockerfile -t mapu-frontend:local .
        if ($LASTEXITCODE -ne 0) { throw "Frontend image build failed (exit $LASTEXITCODE)." }
    }

    # 5. Run full backend API verification (pytest, Ruff, Alembic, PostgreSQL schema)
    Invoke-Check 'Backend API verification suite (verify-api.ps1)' {
        & (Join-Path $repo 'scripts/verify-api.ps1')
        if ($LASTEXITCODE -ne 0) { throw "verify-api.ps1 failed (exit $LASTEXITCODE)." }
    }

    # 6. Validate multilingual translation parity
    Invoke-Check 'Global multilingual translation validation' {
        & node (Join-Path $repo 'frontend/scripts/validate-i18n.mjs')
        if ($LASTEXITCODE -ne 0) { throw "validate-i18n.mjs failed (exit $LASTEXITCODE)." }
    }

    # 7. Run frontend TypeScript and Next.js production build
    Invoke-Check 'Frontend Next.js production build' {
        & npm --prefix frontend run build
        if ($LASTEXITCODE -ne 0) { throw "Frontend build failed (exit $LASTEXITCODE)." }
    }

    # 8. Check Docker container health states
    Invoke-Check 'Docker container health states' {
        $pgState = & docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' mapu-postgres-dev 2>$null
        if ($LASTEXITCODE -ne 0 -or $pgState -ne 'running healthy') {
            throw "mapu-postgres-dev must be running healthy (observed: $pgState)."
        }
        Write-Host "mapu-postgres-dev: $pgState"

        foreach ($svc in @('mapu-api-deploy', 'mapu-frontend-deploy', 'mapu-web-deploy', 'mapu-qdrant-deploy')) {
            $svcState = & docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' $svc 2>$null
            if ($LASTEXITCODE -eq 0) {
                Write-Host "${svc}: $svcState"
                if ($svcState -ne 'running healthy') {
                    throw "$svc is present but not running healthy (observed: $svcState)."
                }
            } else {
                Write-Host "${svc}: not running (simulation stopped)"
            }
        }
    }

    # 9. Reverse proxy routing checks when local deployment simulation is active
    $webRunning = & docker inspect --format '{{.State.Running}}' mapu-web-deploy 2>$null
    if ($LASTEXITCODE -eq 0 -and $webRunning -eq 'true') {
        Invoke-Check 'Reverse proxy live routing & security headers' {
            $deployPort = '8088'
            $deployEnv = Join-Path $repo '.env.deploy'
            if (Test-Path -LiteralPath $deployEnv) {
                foreach ($line in Get-Content -LiteralPath $deployEnv) {
                    if ($line -match '^\s*MAPU_DEPLOY_PORT=(\d+)\s*$') {
                        $deployPort = $Matches[1]
                    }
                }
            }
            $baseUrl = "http://127.0.0.1:$deployPort"

            # Next.js SSR root & security headers
            $rootResp = Invoke-WebRequest -Uri "$baseUrl/" -UseBasicParsing -TimeoutSec 10
            if ($rootResp.StatusCode -ne 200) { throw "Root returned $($rootResp.StatusCode)" }
            if ($rootResp.Content -notmatch '_next/static') { throw 'Root did not serve Next.js application markup.' }
            if ($rootResp.Headers['X-Frame-Options'] -ne 'DENY') { throw 'Missing X-Frame-Options: DENY on root.' }
            if ($rootResp.Headers['X-Content-Type-Options'] -ne 'nosniff') { throw 'Missing X-Content-Type-Options: nosniff on root.' }

            # Deep-link Next.js App Router routes
            foreach ($route in @('/portal', '/login', '/mfa', '/recovery', '/public', '/cadre')) {
                $routeResp = Invoke-WebRequest -Uri "$baseUrl$route" -UseBasicParsing -TimeoutSec 10
                if ($routeResp.StatusCode -ne 200 -or $routeResp.Content -notmatch '_next/static') {
                    throw "Next.js route check failed for $route (status $($routeResp.StatusCode))."
                }
            }

            # Fingerprinted Next.js static asset cache header
            $assetMatch = [regex]::Match($rootResp.Content, '/_next/static/[^"'' ]+\.(?:js|css)')
            if (-not $assetMatch.Success) { throw 'Could not locate fingerprinted /_next/static/* bundle in HTML.' }
            $assetResp = Invoke-WebRequest -Uri "$baseUrl$($assetMatch.Value)" -UseBasicParsing -TimeoutSec 10
            if ($assetResp.StatusCode -ne 200) { throw "Static asset $($assetMatch.Value) returned $($assetResp.StatusCode)" }
            if ($assetResp.Headers['Cache-Control'] -notmatch 'immutable') {
                throw "Expected immutable Cache-Control on $($assetMatch.Value), observed: $($assetResp.Headers['Cache-Control'])"
            }

            # Same-origin /api/health and /api/ready through reverse proxy
            $healthResp = Invoke-RestMethod -Uri "$baseUrl/api/health" -TimeoutSec 10
            if ($healthResp.status -ne 'ok') { throw 'Reverse proxy /api/health did not return ok.' }

            $readyResp = Invoke-RestMethod -Uri "$baseUrl/api/ready" -TimeoutSec 10
            if ($readyResp.status -ne 'ready' -or $readyResp.database -ne 'ok') {
                throw 'Reverse proxy /api/ready did not report database ok.'
            }

            # Confirm OpenAPI docs are blocked publicly through reverse proxy
            $docsBlocked = $false
            try {
                Invoke-WebRequest -Uri "$baseUrl/api/docs" -UseBasicParsing -TimeoutSec 5 | Out-Null
            } catch {
                if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 404) {
                    $docsBlocked = $true
                }
            }
            if (-not $docsBlocked) { throw 'Expected /api/docs to return 404 through reverse proxy.' }

            Write-Host "Verified SPA root, /login fallback, immutable asset ($($assetMatch.Value)), /api/health, /api/ready, and /api/docs=404 at $baseUrl."
        }
    } else {
        Write-Host "`n== Reverse proxy live routing & security headers =="
        Write-Host "SKIPPED (informational): mapu-web-deploy is not currently running. Start with docker compose -f compose.yaml -f compose.deploy.yaml --env-file .env.deploy up -d"
    }
} catch {
    $failures.Add($_.Exception.Message)
} finally {
    while ((Get-Location).Path -ne $savedLocation.Path) { Pop-Location }
}

if ($failures.Count -gt 0) {
    Write-Error ("Deployment verification failed: " + ($failures -join '; '))
    exit 1
}

Write-Host "`nALL DEPLOYMENT VERIFICATION CHECKS PASSED."
exit 0
