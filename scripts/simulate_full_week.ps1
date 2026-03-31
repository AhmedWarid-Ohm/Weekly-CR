param(
    [string]$PythonPath = ""
)

$ErrorActionPreference = "Stop"

$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$runDaily = Join-Path $scriptRoot "run_daily.ps1"
$runWeekly = Join-Path $scriptRoot "run_weekly.ps1"

if (-not (Test-Path $runDaily)) {
    throw "Missing script: $runDaily"
}

if (-not (Test-Path $runWeekly)) {
    throw "Missing script: $runWeekly"
}

$today = (Get-Date).Date
$offsetToMonday = ([int]$today.DayOfWeek + 6) % 7
$monday = $today.AddDays(-$offsetToMonday)

$workdays = 0..4 | ForEach-Object { $monday.AddDays($_) }

Write-Host "Starting full-week simulation for week of $($monday.ToString('yyyy-MM-dd'))." -ForegroundColor Cyan
Write-Host "You will get 5 daily popup windows in sequence, then 1 weekly summary popup." -ForegroundColor Cyan

foreach ($day in $workdays) {
    $isoDay = $day.ToString("yyyy-MM-dd")
    Write-Host "Opening daily prompt for $isoDay..." -ForegroundColor Yellow

    & $runDaily -PythonPath $PythonPath -TargetDate $isoDay -Wait
}

Write-Host "Opening weekly summary popup..." -ForegroundColor Yellow
& $runWeekly -PythonPath $PythonPath -WeekOf ($monday.ToString("yyyy-MM-dd")) -Wait

Write-Host "Full-week simulation completed." -ForegroundColor Green