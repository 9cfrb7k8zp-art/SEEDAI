$ErrorActionPreference = "SilentlyContinue"
$devices = @(Get-PnpDevice | Where-Object { $_.Class -in @("AudioEndpoint", "Media", "Camera", "Bluetooth", "USB") } | ForEach-Object {
    [PSCustomObject]@{
        name = [string]$_.FriendlyName
        status = [string]$_.Status
        class = [string]$_.Class
        problem = [string]$_.Problem
    }
})
$devices | ConvertTo-Json -Compress
