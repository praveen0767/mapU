$ErrorActionPreference = 'Stop'

$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$backupDir = Join-Path $repo 'backups/postgres'
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null

$container = 'mapu-postgres-dev'
$state = & docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' $container 2>$null
if ($LASTEXITCODE -ne 0 -or $state -ne 'running healthy') {
    throw "Container $container is not running healthy (observed: $state)."
}

$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMdd-HHmmssZ')
$dumpFile = Join-Path $backupDir "mapu_dev_$stamp.dump"
$shaFile = "$dumpFile.sha256"
$verifyDb = 'mapu_restore_verify'

Write-Host "== Creating PostgreSQL custom-format backup =="
& docker exec $container pg_dump -U mapu_dev -d mapu_dev -Fc -f "/tmp/mapu_dev_$stamp.dump"
if ($LASTEXITCODE -ne 0) { throw 'pg_dump failed.' }
& docker cp "${container}:/tmp/mapu_dev_$stamp.dump" $dumpFile
if ($LASTEXITCODE -ne 0) { throw 'docker cp backup failed.' }
& docker exec $container rm -f "/tmp/mapu_dev_$stamp.dump" | Out-Null

$hash = (Get-FileHash -LiteralPath $dumpFile -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  $(Split-Path -Leaf $dumpFile)" | Set-Content -LiteralPath $shaFile -Encoding ascii
$sizeBytes = (Get-Item -LiteralPath $dumpFile).Length
Write-Host "PASS: Backup created: $(Split-Path -Leaf $dumpFile) ($sizeBytes bytes)"
Write-Host "PASS: SHA-256: $hash"

# Re-verify checksum before restore
$recheck = (Get-FileHash -LiteralPath $dumpFile -Algorithm SHA256).Hash.ToLowerInvariant()
if ($recheck -ne $hash) { throw 'Backup checksum verification failed.' }

Write-Host "`n== Verifying restore into disposable database '$verifyDb' =="
try {
    & docker exec $container psql -U mapu_dev -d postgres -c "DROP DATABASE IF EXISTS $verifyDb;" | Out-Null
    & docker exec $container psql -U mapu_dev -d postgres -c "CREATE DATABASE $verifyDb OWNER mapu_dev;" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Failed to create disposable verification DB $verifyDb." }

    & docker cp $dumpFile "${container}:/tmp/verify_restore.dump"
    & docker exec $container pg_restore -U mapu_dev -d $verifyDb --no-owner --exit-on-error /tmp/verify_restore.dump
    if ($LASTEXITCODE -ne 0) { throw 'pg_restore into verification DB failed.' }

    $tableCount = (& docker exec $container psql -U mapu_dev -d $verifyDb -tAc "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';").Trim()
    $alembicVer = (& docker exec $container psql -U mapu_dev -d $verifyDb -tAc "SELECT version_num FROM alembic_version LIMIT 1;").Trim()
    Write-Host "PASS: Restored DB public table count = $tableCount"
    Write-Host "PASS: Restored DB alembic_version = $alembicVer"
    if ([int]$tableCount -lt 26) { throw "Expected at least 26 restored tables, observed $tableCount." }
} finally {
    & docker exec $container rm -f /tmp/verify_restore.dump 2>$null | Out-Null
    & docker exec $container psql -U mapu_dev -d postgres -c "DROP DATABASE IF EXISTS $verifyDb;" 2>$null | Out-Null
    Write-Host "PASS: Disposable verification database '$verifyDb' cleaned up; mapu_dev untouched."
}
