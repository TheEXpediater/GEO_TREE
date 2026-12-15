$names = 'Docker Desktop', 'com.docker.backend', 'com.docker.build', 'docker-agent'
foreach ($n in $names) {
  Get-Process -Name $n -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 5
$exe = 'C:\Users\Admin\AppData\Local\Programs\DockerDesktop\Docker Desktop.exe'
if (-not (Test-Path -LiteralPath $exe)) { Write-Output 'Docker Desktop exe not found'; exit 1 }
Start-Process -FilePath $exe
Write-Output 'Docker Desktop launch requested'
