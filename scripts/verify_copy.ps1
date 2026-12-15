param(
  [string]$Source = 'C:\CAPSTONE.2',
  [string]$Destination = 'D:\CAPSTONE.2'
)

function Get-Tree([string]$Root) {
  $prefix = $Root.TrimEnd('\').Length + 1
  Get-ChildItem -LiteralPath $Root -Recurse -File -Force -ErrorAction SilentlyContinue |
    ForEach-Object { [pscustomobject]@{ Rel = $_.FullName.Substring($prefix); Len = $_.Length } }
}

Write-Output 'scanning source...'
$src = Get-Tree $Source
Write-Output 'scanning destination...'
$dst = Get-Tree $Destination

Write-Output ("source files={0} bytes={1}" -f $src.Count, ($src | Measure-Object Len -Sum).Sum)
Write-Output ("dest   files={0} bytes={1}" -f $dst.Count, ($dst | Measure-Object Len -Sum).Sum)

$srcMap = @{}
foreach ($f in $src) { $srcMap[$f.Rel] = $f.Len }
$missing = @()
$diffSize = @()
foreach ($f in $dst) {
  if (-not $srcMap.ContainsKey($f.Rel)) { $missing += "EXTRA_IN_DEST: $($f.Rel)" }
  elseif ($srcMap[$f.Rel] -ne $f.Len) { $diffSize += "SIZE_DIFFERS: $($f.Rel)" }
}
$extra = @()
foreach ($f in $src) {
  if (-not (Test-Path -LiteralPath (Join-Path $Destination $f.Rel))) { $extra += "MISSING_IN_DEST: $($f.Rel)" }
}
Write-Output ("missing_in_dest={0} extra_in_dest={1} size_mismatch={2}" -f $extra.Count, $missing.Count, $diffSize.Count)
$extra | Select-Object -First 20 | ForEach-Object { Write-Output $_ }
$missing | Select-Object -First 20 | ForEach-Object { Write-Output $_ }
$diffSize | Select-Object -First 20 | ForEach-Object { Write-Output $_ }
