$ErrorActionPreference = 'Stop'

$uv4Candidates = @(
    'D:\UV4\UV4.exe',
    'C:\Keil_v5\UV4\UV4.exe'
)
$uv4 = $uv4Candidates | Where-Object { Test-Path -LiteralPath $_ } |
    Select-Object -First 1
if (-not $uv4) {
    throw 'UV4.exe not found. Update build.ps1 with the local Keil path.'
}

$mdk = Join-Path $PSScriptRoot 'MDK-ARM'
$project = Join-Path $mdk 'UartDhtLab.uvprojx'
$log = Join-Path $mdk 'build-local.log'
$process = Start-Process -FilePath $uv4 `
    -ArgumentList @('-r', $project, '-j0', '-o', $log) `
    -WorkingDirectory $mdk -WindowStyle Hidden -Wait -PassThru

Get-Content -LiteralPath $log -Tail 8
if ($process.ExitCode -ne 0) {
    throw "Keil rebuild failed with exit code $($process.ExitCode)"
}
