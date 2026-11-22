[CmdletBinding()]
param(
    [int]$TimeoutSeconds = 180
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location -LiteralPath $repoRoot
$composeFiles = @('-f', 'compose.yaml', '-f', 'compose.dev.yaml')
$docker = Get-Command docker -ErrorAction SilentlyContinue
if (-not $docker) { throw 'Docker CLI was not found. Install Docker Desktop and try again.' }

function Test-DockerEngine {
    & $docker.Source info 2>$null | Out-Null
    return $LASTEXITCODE -eq 0
}

if (-not (Test-DockerEngine)) {
    $desktopPaths = @(
        (Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\Docker Desktop.exe')
    )
    $desktop = $desktopPaths | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $desktop) { throw 'Docker CLI is installed, but the Docker Engine is not running and Docker Desktop was not found.' }
    Write-Host 'Starting Docker Desktop...' -ForegroundColor Yellow
    Start-Process -FilePath $desktop -WindowStyle Hidden
    $engineDeadline = (Get-Date).AddMinutes(3)
    while ((Get-Date) -lt $engineDeadline -and -not (Test-DockerEngine)) { Start-Sleep -Seconds 3 }
    if (-not (Test-DockerEngine)) { throw 'Docker Desktop did not make its Engine available within three minutes.' }
}

function Read-Port([string]$key, [int]$fallback) {
    $envFile = Join-Path $repoRoot '.env'
    if (-not (Test-Path -LiteralPath $envFile)) { return $fallback }
    foreach ($line in Get-Content -LiteralPath $envFile) {
        if ($line -match "^\s*$([regex]::Escape($key))\s*=\s*(\d+)\s*$") { return [int]$Matches[1] }
    }
    return $fallback
}

function Assert-ProjectContainer([string]$name) {
    $containerId = & $docker.Source ps -aq --filter "name=^/$name$" 2>$null
    if (-not $containerId) { return }
    $labels = (& $docker.Source inspect $name --format '{{json .Config.Labels}}' 2>$null) | ConvertFrom-Json
    $identity = $labels.PSObject.Properties['com.docker.compose.project.working_dir'].Value
    if (-not $identity -or $identity.Trim() -ne $repoRoot) {
        throw "Container $name has Compose working directory '$identity', not '$repoRoot'. It was left untouched."
    }
}

function Assert-PortAvailable([int]$port, [string]$expectedContainer) {
    $publishers = @(& $docker.Source ps --filter "publish=$port" --format '{{.Names}}' 2>$null)
    $foreign = @($publishers | Where-Object { $_ -and $_ -ne $expectedContainer })
    if ($foreign.Count -gt 0) { throw "Port $port is published by other container(s): $($foreign -join ', '). They were left running." }

    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
    if ($listeners.Count -gt 0 -and $publishers -notcontains $expectedContainer) {
        $owners = $listeners | ForEach-Object {
            $process = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
            if ($process) { "$($process.ProcessName) (PID $($_.OwningProcess))" } else { "PID $($_.OwningProcess)" }
        } | Sort-Object -Unique
        throw "Port $port is already held by $($owners -join ', '), outside the expected $expectedContainer container. Nothing was stopped."
    }

    if ($publishers -contains $expectedContainer) {
        $labels = (& $docker.Source inspect $expectedContainer --format '{{json .Config.Labels}}' 2>$null) | ConvertFrom-Json
        $identity = $labels.PSObject.Properties['com.docker.compose.project.working_dir'].Value
        if ($LASTEXITCODE -eq 0 -and $identity -and $identity.Trim() -and $identity.Trim() -ne $repoRoot) {
            throw "Container $expectedContainer belongs to '$($identity.Trim())', not '$repoRoot'. It was left untouched."
        }
    }
}

$webPort = Read-Port 'GEO_TREE_WEB_HOST_PORT' 5173
$apiPort = Read-Port 'GEO_TREE_API_HOST_PORT' 8000
Assert-ProjectContainer 'geo-tree-mongodb'
Assert-ProjectContainer 'geo-tree-backend'
Assert-ProjectContainer 'geo-tree-web'
Assert-PortAvailable $webPort 'geo-tree-web'
Assert-PortAvailable $apiPort 'geo-tree-backend'

Write-Host "Starting VANE Docker development from $repoRoot" -ForegroundColor Green
Write-Host 'Building only the Vite image; source code is bind-mounted and node_modules stays in a Docker volume.'
& $docker.Source compose @composeFiles build web
if ($LASTEXITCODE -ne 0) { throw 'The Vite Docker image build failed. See the Docker output above.' }

Write-Host 'Starting/reusing MongoDB, FastAPI, and Vite. Existing named data volumes are retained.'
& $docker.Source compose @composeFiles up -d mongodb backend web
if ($LASTEXITCODE -ne 0) {
    & $docker.Source compose @composeFiles logs --tail 80 mongodb backend web
    throw 'Docker Compose could not start the required services. See the logs above.'
}

$webUrl = "http://127.0.0.1:$webPort/"
$apiUrl = "http://127.0.0.1:$apiPort/api/v1/health"
$null = Add-Type -AssemblyName System.Net.Http
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$webReady = $false
$apiReady = $false
$httpClient = [System.Net.Http.HttpClient]::new()
while ((Get-Date) -lt $deadline -and (-not $webReady -or -not $apiReady)) {
    if (-not $webReady) {
        try {
            $page = $httpClient.GetAsync($webUrl).GetAwaiter().GetResult()
            $html = $page.Content.ReadAsStringAsync().GetAwaiter().GetResult()
            $webReady = $page.IsSuccessStatusCode -and $html.Contains('/@vite/client')
        } catch { }
    }
    if (-not $apiReady) {
        try {
            $health = Invoke-RestMethod -Uri "http://127.0.0.1:$webPort/api/v1/health" -TimeoutSec 5
            $apiReady = $health.status -eq 'ok'
        } catch { }
    }
    if (-not $webReady -or -not $apiReady) { Start-Sleep -Seconds 2 }
}

if (-not $webReady -or -not $apiReady) {
    & $docker.Source compose @composeFiles ps
    & $docker.Source compose @composeFiles logs --tail 100 backend web
    throw "Startup verification failed (Vite=$webReady, proxied API=$apiReady). See container logs above."
}

$sourceUrl = "http://127.0.0.1:$webPort/src/features/ai-models/AIModelPage.tsx"
try {
    $sourceResponse = $httpClient.GetAsync($sourceUrl).GetAwaiter().GetResult()
    $source = $sourceResponse.Content.ReadAsStringAsync().GetAwaiter().GetResult()
    if (-not $sourceResponse.IsSuccessStatusCode -or -not $source.Contains('Train / Rebuild Model')) { throw 'Vite is not serving the current AI Model source.' }
} catch {
    & $docker.Source compose @composeFiles logs --tail 100 web
    throw "Vite is running but the current React source did not verify: $($_.Exception.Message)"
}
$httpClient.Dispose()

Write-Host ''
Write-Host 'VANE Docker development is ready:' -ForegroundColor Green
Write-Host "  Web (Vite HMR): $webUrl"
Write-Host "  API through Vite proxy: http://127.0.0.1:$webPort/api/v1/health"
Write-Host "  Production-like backend: http://127.0.0.1:$apiPort/"
Write-Host '  API, uploads, and download are proxied to the FastAPI backend on the Compose network.'
