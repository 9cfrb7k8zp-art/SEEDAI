$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$php = Get-Command php.exe -ErrorAction Stop
$node = Get-Command node.exe -ErrorAction Stop

$phpListener = Get-NetTCPConnection -LocalAddress "127.0.0.1" -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue
if (-not $phpListener) {
    Start-Process -FilePath $php.Source -ArgumentList @("-S", "127.0.0.1:8765", "-t", $root) -WindowStyle Hidden
    Start-Sleep -Milliseconds 900
}

$nodeListener = Get-NetTCPConnection -LocalAddress "127.0.0.1" -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue
if ($nodeListener) {
    Write-Host "Nuance Node service is already listening at http://127.0.0.1:3000"
    Write-Host "SEED PHP frames are listening at http://127.0.0.1:8765"
    exit 0
}

Set-Location $root
Write-Host "Starting Nuance + SEED Frames..."
& $node.Source --env-file=.env server.mjs
