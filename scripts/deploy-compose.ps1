param(
    [string]$ApiImage = "freshmart-api:1.1.0",
    [string]$WebImage = "freshmart-web:1.1.0",
    [string]$AppVersion = "1.1.0",
    [string]$WebPort = "8088"
)

$ErrorActionPreference = "Stop"
$env:API_IMAGE = $ApiImage
$env:WEB_IMAGE = $WebImage
$env:APP_VERSION = $AppVersion
$env:WEB_PORT = $WebPort

Write-Host "[deploy] Starting PostgreSQL..."
docker compose up -d db

Write-Host "[deploy] Starting API ($ApiImage)..."
docker compose up -d --no-deps --build api

$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/ready" -TimeoutSec 2
        if ($resp.ready -eq $true) { $ready = $true; break }
    } catch {}
    Start-Sleep -Seconds 2
}
if (-not $ready) { throw "API failed readiness check." }

Write-Host "[deploy] Starting Web ($WebImage) on port $WebPort..."
docker compose up -d --no-deps --build web

Start-Sleep -Seconds 3
$health = Invoke-RestMethod -Uri "http://127.0.0.1:$WebPort/health" -TimeoutSec 5
Write-Host "[deploy] FreshMart deployed: $($health | ConvertTo-Json -Compress)"
