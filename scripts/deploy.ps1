# ConsultAI — Docker deploy (prod overlay + alternate ports)
# Run from repository root: .\scripts\deploy.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$ComposeFiles = @(
    "-f", "docker-compose.yml",
    "-f", "docker-compose.prod.yml",
    "-f", "docker-compose.ports.yml"
)

Write-Host "==> Starting Postgres and Redis..."
docker compose @ComposeFiles up -d postgres redis

Write-Host "==> Waiting for Postgres..."
$pgUser = "postgres"
if ($env:POSTGRES_USER) { $pgUser = $env:POSTGRES_USER }
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    docker compose @ComposeFiles exec -T postgres pg_isready -U $pgUser 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $ready) {
    docker compose @ComposeFiles exec -T postgres pg_isready -U $pgUser
    if ($LASTEXITCODE -ne 0) { throw "Postgres did not become ready" }
}

Write-Host "==> Building images..."
docker compose @ComposeFiles build api worker web

Write-Host "==> Running migrations..."
docker compose @ComposeFiles run --rm api alembic upgrade head

Write-Host "==> Starting API, worker, and web..."
docker compose @ComposeFiles up -d api worker web

Write-Host ""
Write-Host "Deploy complete."
Write-Host "  UI:  http://localhost:3002"
Write-Host "  API: http://localhost:8010/v1"
Write-Host "  Health: http://localhost:8010/health/ready"
Write-Host ""
docker compose @ComposeFiles ps
