$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $repoRoot

$docker = Get-Command docker -ErrorAction Stop
& $docker.Source version --format "{{.Server.Version}}" 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    $desktopCandidates = @(
        (Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\DockerDesktop\Docker Desktop.exe")
    )
    $desktop = $desktopCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $desktop) { throw "Docker Engine is unavailable and Docker Desktop was not found in its standard install locations." }
    Start-Process -FilePath $desktop -WindowStyle Hidden
    $deadline = (Get-Date).AddMinutes(3)
    do {
        Start-Sleep -Seconds 3
        & $docker.Source version --format "{{.Server.Version}}" 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { break }
    } while ((Get-Date) -lt $deadline)
    if ($LASTEXITCODE -ne 0) { throw "Docker Desktop started but its Engine did not become ready within three minutes." }
}

$composeVersion = (& $docker.Source compose version --short 2>$null)
if ($LASTEXITCODE -ne 0) { throw "Docker Compose v2 is required." }
$gitRevision = (git rev-parse --short=12 HEAD 2>$null)
if ($LASTEXITCODE -eq 0) {
    if ((git status --porcelain 2>$null).Count -gt 0) { $gitRevision = "$gitRevision-dirty" }
    $env:GEO_TREE_CODE_REVISION = $gitRevision
}

$signingDirectory = Join-Path $env:USERPROFILE "GeoTreeSigning"
$signingProperties = Join-Path $signingDirectory "geotree-distribution-signing.properties"
if (Test-Path -LiteralPath $signingProperties) {
    $env:GEO_TREE_SIGNING_DIR = $signingDirectory
    Write-Host "Existing external release signer found; APK release builds are enabled."
} else {
    Remove-Item Env:GEO_TREE_SIGNING_DIR -ErrorAction SilentlyContinue
    Write-Warning "External release signing properties were not found; console and training work, but release APK builds will fail validation."
}

$composeFiles = @('-f', 'compose.yaml', '-f', 'compose.dev.yaml')
& $docker.Source compose @composeFiles up -d mongodb backend web apk-builder
if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed to start the local model console." }
Write-Host "VANE Docker development: http://127.0.0.1:5173"
$mongoBinding = & $docker.Source compose @composeFiles port mongodb 27017 2>$null
Write-Host "Local API: http://localhost:8000 | Local MongoDB: $mongoBinding"
