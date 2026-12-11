<#
.SYNOPSIS
    Launches COMSOL Multiphysics Server in the background with multi-connection support.
#>

param(
    [int]$Port = 2036,
    [switch]$KeepRunning = $true
)

# COMSOL_ROOT env var first, candidate auto-detection fallback (cross-machine resilient)
$comsolRoot = if ($env:COMSOL_ROOT) {
    $env:COMSOL_ROOT
} else {
    $candidates = @(
        'C:\Program Files\COMSOL\COMSOL64\Multiphysics',
        'C:\Program Files\COMSOL\COMSOL63\Multiphysics',
        'D:\Program Files\COMSOL\COMSOL64\Multiphysics',
        'D:\Program Files\COMSOL\COMSOL63\Multiphysics'
    )
    $found = $candidates | Where-Object { Test-Path (Join-Path $_ "bin\win64\comsolmphserver.exe") } | Select-Object -First 1
    if ($found) { $found } else {
        Write-Error "COMSOL_ROOT is not set and no standard COMSOL installation was found. Set `$env:COMSOL_ROOT."
        exit 1
    }
}
$serverExe = Join-Path $comsolRoot "bin\win64\comsolmphserver.exe"

if (-not (Test-Path $serverExe)) {
    Write-Error "COMSOL server executable not found at: $serverExe"
    exit 1
}

$args = @("-port", "$Port")
if ($KeepRunning) {
    $args += @("-multi", "on")
}

Write-Host "Starting COMSOL Multiphysics Server on port $Port with args: $($args -join ' ')..."
$proc = Start-Process -FilePath $serverExe -ArgumentList ($args -join " ") -PassThru -WindowStyle Minimized

Start-Sleep -Seconds 3
$conn = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue
if ($conn) {
    Write-Host "COMSOL Server successfully listening on port $Port (PID: $($proc.Id))."
} else {
    Write-Warning "Port $Port is not yet detected. Process may still be initializing."
}
