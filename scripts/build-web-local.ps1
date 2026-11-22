[CmdletBinding()]
param(
    [int]$TimeoutSeconds = 180
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location -LiteralPath $repoRoot
$docker = Get-Command docker -ErrorAction SilentlyContinue
$npm = Get-Command npm -ErrorAction SilentlyContinue
if (-not $docker) { throw 'Docker CLI was not found.' }
if (-not $npm) { throw 'Node.js/npm is required to build the web frontend. Install Node.js and run this again.' }
& $docker.Source info 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Docker Engine is not running. Start Docker Desktop and try again.' }

function Assert-ProjectContainer([string]$name) {
    $containerId = & $docker.Source ps -aq --filter "name=^/$name$" 2>$null
    if (-not $containerId) { return }
    $labels = (& $docker.Source inspect $name --format '{{json .Config.Labels}}' 2>$null) | ConvertFrom-Json
    $identity = $labels.PSObject.Properties['com.docker.compose.project.working_dir'].Value
    if (-not $identity -or $identity.Trim() -ne $repoRoot) {
        throw "Container $name has Compose working directory '$identity', not '$repoRoot'. It was left untouched."
    }
}

Assert-ProjectContainer 'geo-tree-mongodb'
Assert-ProjectContainer 'geo-tree-backend'

$apiPort = 8000
$envFile = Join-Path $repoRoot '.env'
if (Test-Path -LiteralPath $envFile) {
    foreach ($line in Get-Content -LiteralPath $envFile) {
        if ($line -match '^\s*GEO_TREE_API_HOST_PORT\s*=\s*(\d+)\s*$') { $apiPort = [int]$Matches[1] }
    }
}

$publishers = @(& $docker.Source ps --filter "publish=$apiPort" --format '{{.Names}}' 2>$null)
$foreign = @($publishers | Where-Object { $_ -and $_ -ne 'geo-tree-backend' })
if ($foreign.Count -gt 0) { throw "API port $apiPort is published by $($foreign -join ', '). No container was stopped." }
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort $apiPort -ErrorAction SilentlyContinue)
if ($listeners.Count -gt 0 -and $publishers -notcontains 'geo-tree-backend') {
    $pids = ($listeners | Select-Object -ExpandProperty OwningProcess -Unique) -join ', '
    throw "API port $apiPort is held by non-project process PID(s) $pids. No process was stopped."
}

$webDir = Join-Path $repoRoot 'web'
$nodeModules = Join-Path $webDir 'node_modules'
$stamp = Join-Path $nodeModules '.vane-package-lock-sha256'
$lockHash = (Get-FileHash -LiteralPath (Join-Path $webDir 'package-lock.json') -Algorithm SHA256).Hash.ToLowerInvariant()
$installedHash = if (Test-Path -LiteralPath $stamp) { (Get-Content -LiteralPath $stamp -Raw).Trim() } else { '' }
if (-not (Test-Path -LiteralPath $nodeModules) -or $installedHash -ne $lockHash) {
    Write-Host 'Installing the locked web dependencies (node_modules is missing or package-lock.json changed)...' -ForegroundColor Yellow
    Push-Location -LiteralPath $webDir
    try {
        & $npm.Source ci --no-fund --no-audit
        if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
        Set-Content -LiteralPath $stamp -Value $lockHash -NoNewline -Encoding ascii
    } finally { Pop-Location }
}

Write-Host 'Building the React frontend into backend/web_dist...' -ForegroundColor Green
Push-Location -LiteralPath $webDir
try {
    & $npm.Source run build
    if ($LASTEXITCODE -ne 0) { throw 'npm run build failed.' }
} finally { Pop-Location }

$distDir = Join-Path $repoRoot 'backend\web_dist'
$distIndex = Join-Path $distDir 'index.html'
$distLogo = Join-Path $distDir 'vane-logo.png'
if (-not (Test-Path -LiteralPath $distIndex) -or -not (Test-Path -LiteralPath $distLogo)) {
    throw 'The current Vite build is incomplete: backend/web_dist/index.html or vane-logo.png is missing.'
}
$builtHtml = Get-Content -LiteralPath $distIndex -Raw
if ($builtHtml -notmatch 'VANE.{0,8}Smart Tamarind Care') { throw 'backend/web_dist/index.html does not contain the current VANE page title.' }
$localIndexHash = (Get-FileHash -LiteralPath $distIndex -Algorithm SHA256).Hash
$localLogoHash = (Get-FileHash -LiteralPath $distLogo -Algorithm SHA256).Hash
Write-Host "Verified frontend output: $distIndex (SHA-256 $localIndexHash)"

Write-Host 'Starting/reusing MongoDB without rebuilding it, then waiting for its health check...' -ForegroundColor Green
& $docker.Source compose up -d mongodb
if ($LASTEXITCODE -ne 0) { throw 'Could not start/reuse the existing MongoDB service.' }
$mongoBefore = (& $docker.Source inspect geo-tree-mongodb 2>$null) | ConvertFrom-Json
$mongoVolumeBefore = ($mongoBefore.Mounts | Where-Object Destination -eq '/data/db' | Select-Object -First 1).Name
$mongoDeadline = (Get-Date).AddSeconds($TimeoutSeconds)
do {
    $mongoHealth = & $docker.Source inspect geo-tree-mongodb --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' 2>$null
    if ($mongoHealth -eq 'healthy') { break }
    Start-Sleep -Seconds 2
} while ((Get-Date) -lt $mongoDeadline)
if ($mongoHealth -ne 'healthy') { throw 'MongoDB did not become healthy. It was not rebuilt or reset.' }

Write-Host 'Building only the backend image so it receives the verified frontend...' -ForegroundColor Green
& $docker.Source compose build backend
if ($LASTEXITCODE -ne 0) { throw 'Backend image build failed. The running backend was left in place.' }

Write-Host 'Recreating only the backend container; MongoDB and named volumes are not recreated.' -ForegroundColor Green
& $docker.Source compose up -d --no-deps --force-recreate backend
if ($LASTEXITCODE -ne 0) { throw 'Backend container restart failed. Check: docker compose logs backend' }

$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$healthy = $false
while ((Get-Date) -lt $deadline -and -not $healthy) {
    try {
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:$apiPort/api/v1/health" -TimeoutSec 5
        $healthy = $health.status -eq 'ok'
    } catch { Start-Sleep -Seconds 2 }
}
if (-not $healthy) {
    & $docker.Source compose logs --tail 100 backend
    throw 'The restarted backend did not become healthy. See the logs above.'
}

$mongoAfter = (& $docker.Source inspect geo-tree-mongodb 2>$null) | ConvertFrom-Json
$mongoVolumeAfter = ($mongoAfter.Mounts | Where-Object Destination -eq '/data/db' | Select-Object -First 1).Name
if ($mongoVolumeBefore -and $mongoVolumeBefore -ne $mongoVolumeAfter) {
    throw "MongoDB data volume identity changed unexpectedly ('$mongoVolumeBefore' -> '$mongoVolumeAfter'). Stop and inspect Docker state."
}

$tempIndex = Join-Path $env:TEMP ("vane-local-index-{0}.html" -f [guid]::NewGuid().ToString('N'))
$tempLogo = Join-Path $env:TEMP ("vane-local-logo-{0}.png" -f [guid]::NewGuid().ToString('N'))
$null = Add-Type -AssemblyName System.Net.Http
$httpClient = [System.Net.Http.HttpClient]::new()
try {
    $remoteIndex = $httpClient.GetByteArrayAsync("http://127.0.0.1:$apiPort/").GetAwaiter().GetResult()
    $remoteLogo = $httpClient.GetByteArrayAsync("http://127.0.0.1:$apiPort/vane-logo.png").GetAwaiter().GetResult()
    [System.IO.File]::WriteAllBytes($tempIndex, $remoteIndex)
    [System.IO.File]::WriteAllBytes($tempLogo, $remoteLogo)
    $servedIndexHash = (Get-FileHash -LiteralPath $tempIndex -Algorithm SHA256).Hash
    $servedLogoHash = (Get-FileHash -LiteralPath $tempLogo -Algorithm SHA256).Hash
    if ($servedIndexHash -ne $localIndexHash -or $servedLogoHash -ne $localLogoHash) {
        throw 'Port 8000 is not serving the exact frontend index and logo just built into backend/web_dist.'
    }
} finally {
    $httpClient.Dispose()
    Remove-Item -LiteralPath $tempIndex, $tempLogo -Force -ErrorAction SilentlyContinue
}

Write-Host ''
Write-Host 'Production-like local VANE build is ready:' -ForegroundColor Green
Write-Host "  http://127.0.0.1:$apiPort/"
Write-Host "  Frontend index SHA-256: $servedIndexHash"
Write-Host "  Logo SHA-256: $servedLogoHash"
if ($mongoVolumeBefore) { Write-Host "  MongoDB data volume preserved: $mongoVolumeBefore" }
