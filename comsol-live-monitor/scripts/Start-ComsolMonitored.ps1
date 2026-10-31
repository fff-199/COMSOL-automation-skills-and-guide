[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Script,

    [string]$Python = "python",

    [string]$OutputDir = "comsol_monitor",

    [string]$Title = "COMSOL 后台求解器监控",

    [double]$Interval = 5.0,

    [double]$WarningFreeGB = 4.0,

    [double]$CriticalFreeGB = 2.0,

    [double]$StaleAfterSeconds = 300.0,

    [string[]]$ScriptArgs = @(),

    [switch]$NoOpenDashboard
)

$ErrorActionPreference = "Stop"
$tool = Join-Path $PSScriptRoot "comsol_live_monitor.py"
$scriptPath = (Resolve-Path -LiteralPath $Script).Path
$outputPath = [System.IO.Path]::GetFullPath($OutputDir)
New-Item -ItemType Directory -Path $outputPath -Force | Out-Null

$stdout = Join-Path $outputPath "solve_stdout.log"
$stderr = Join-Path $outputPath "solve_stderr.log"
$dashboard = Join-Path $outputPath "solver_dashboard.html"

function Quote-ProcessArgument([string]$Value) {
    return '"' + $Value.Replace('"', '\"') + '"'
}

$arguments = @(
    "-u",
    (Quote-ProcessArgument $tool),
    "run",
    "--output-dir", (Quote-ProcessArgument $outputPath),
    "--title", (Quote-ProcessArgument $Title),
    "--interval", $Interval.ToString([Globalization.CultureInfo]::InvariantCulture),
    "--warning-free-gb", $WarningFreeGB.ToString([Globalization.CultureInfo]::InvariantCulture),
    "--critical-free-gb", $CriticalFreeGB.ToString([Globalization.CultureInfo]::InvariantCulture),
    "--stale-after", $StaleAfterSeconds.ToString([Globalization.CultureInfo]::InvariantCulture),
    "--stdout-log", (Quote-ProcessArgument $stdout),
    "--stderr-log", (Quote-ProcessArgument $stderr),
    (Quote-ProcessArgument $scriptPath)
)
if ($ScriptArgs.Count -gt 0) {
    $arguments += "--"
    $arguments += $ScriptArgs | ForEach-Object { Quote-ProcessArgument $_ }
}

$process = Start-Process `
    -FilePath $Python `
    -ArgumentList ($arguments -join " ") `
    -WorkingDirectory (Split-Path -Parent $scriptPath) `
    -RedirectStandardOutput $stdout `
    -RedirectStandardError $stderr `
    -WindowStyle Hidden `
    -PassThru

@{
    pid = $process.Id
    started_at = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    python = $Python
    script = $scriptPath
    output_dir = $outputPath
    stdout = $stdout
    stderr = $stderr
    dashboard = $dashboard
    warning_free_gb = $WarningFreeGB
    critical_free_gb = $CriticalFreeGB
    stale_after_s = $StaleAfterSeconds
} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $outputPath "launch.json") -Encoding UTF8

if (-not $NoOpenDashboard) {
    $deadline = (Get-Date).AddSeconds(30)
    while (-not (Test-Path -LiteralPath $dashboard) -and (Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 500
    }
    if (Test-Path -LiteralPath $dashboard) {
        Start-Process -FilePath $dashboard
    }
}

[pscustomobject]@{
    PID = $process.Id
    Dashboard = $dashboard
    Status = (Join-Path $outputPath "solver_status.json")
    Progress = (Join-Path $outputPath "comsol_progress.log")
    Stdout = $stdout
    Stderr = $stderr
}
