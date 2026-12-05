param()

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $repoRoot
try {
    $dockerCommand = Get-Command docker -ErrorAction Stop
    $mongoId = (& $dockerCommand.Source compose ps -q mongodb).Trim()
    $backendId = (& $dockerCommand.Source compose ps -q backend).Trim()
    if (-not $mongoId -or -not $backendId) { throw 'Local Compose mongodb and backend containers must both be running.' }

    $mongo = ((& $dockerCommand.Source inspect $mongoId) | ConvertFrom-Json)[0]
    $backend = ((& $dockerCommand.Source inspect $backendId) | ConvertFrom-Json)[0]
    foreach ($container in @(@{ Name = 'MongoDB'; Value = $mongo; Service = 'mongodb' }, @{ Name = 'backend'; Value = $backend; Service = 'backend' })) {
        if ($container.Value.State.Status -ne 'running') { throw "$($container.Name) container is not running." }
        if ($container.Value.Config.Labels.'com.docker.compose.project' -ne 'geo_tree' -or
            $container.Value.Config.Labels.'com.docker.compose.service' -ne $container.Service) {
            throw "$($container.Name) is not the expected geo_tree Compose service; refusing account changes."
        }
    }

    $mongoBindings = $mongo.NetworkSettings.Ports.'27017/tcp'
    if (-not $mongoBindings -or @($mongoBindings | Where-Object { $_.HostIp -in @('127.0.0.1', '::1') }).Count -eq 0) {
        throw 'MongoDB does not have the expected loopback-only development port binding.'
    }
    $backendEnv = @($backend.Config.Env)
    foreach ($expected in @('ENVIRONMENT=development', 'MONGO_URI=mongodb://mongodb:27017', 'MONGO_DATABASE=geo_tree')) {
        if ($backendEnv -notcontains $expected) { throw "Backend environment is missing expected local value '$expected'; refusing account changes." }
    }

    Write-Host 'Verified target: geo_tree Compose project, local mongodb service, development backend, database geo_tree.'
    Write-Host 'The provisioning command will back up and list users before requesting deletion confirmation.'
    $scriptPath = Join-Path $repoRoot 'backend/scripts/provision_local_test_accounts.py'
    & $dockerCommand.Source cp $scriptPath "$($backend.Id):/app/scripts/provision_local_test_accounts.py"
    if ($LASTEXITCODE -ne 0) { throw 'Could not copy the provisioning utility into the verified local backend container.' }
    & $dockerCommand.Source compose exec --interactive --tty --env VANE_LOCAL_DOCKER_VERIFIED=geo-tree backend python -m scripts.provision_local_test_accounts
    if ($LASTEXITCODE -ne 0) { throw "Provisioning stopped or failed (exit $LASTEXITCODE)." }
}
finally {
    Pop-Location
}
