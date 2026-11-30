# AURIS - start the whole system with one command (SCRUM-15, HLD §3.7.1)
# Windows version of scripts/bootstrap.sh; it does the same two steps.
#
# 1) Creates .env from .env.example if .env does not exist. An existing .env is
#    never overwritten, so the script is safe to run again.
# 2) Builds the images and starts the 4 services. Compose starts them in the
#    order broker -> backend -> worker -> frontend (depends_on + healthchecks).
#    "--wait" returns only when all services are healthy, or fails.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1

$ErrorActionPreference = 'Stop'

# Run from the repository root, wherever the script is called from.
Set-Location (Join-Path $PSScriptRoot '..')

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error 'docker was not found. Install Docker Desktop first.'
    exit 1
}

if (Test-Path '.env') {
    Write-Host '.env already exists; keeping it.'
} else {
    Copy-Item '.env.example' '.env'
    Write-Host 'Created .env from .env.example.'
}

# The first build installs SUMO and the npm packages, so it can take several
# minutes. The timeout only covers the wait for "healthy" after the build.
docker compose up -d --build --wait --wait-timeout 300
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
docker compose ps

# Read the published port from .env.
$port = '8080'
$line = Select-String -Path '.env' -Pattern '^AURIS_HTTP_PORT=(.+)$' | Select-Object -Last 1
if ($line) { $port = $line.Matches[0].Groups[1].Value.Trim() }
Write-Host "AURIS is running: http://localhost:$port"
