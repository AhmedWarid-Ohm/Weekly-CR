param(
    [string]$TaskPrefix = "WeeklyCR",
    [string]$PythonPath = ""
)

$ErrorActionPreference = "Stop"

$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$dailyScript = Join-Path $scriptRoot "run_daily.ps1"
$weeklyScript = Join-Path $scriptRoot "run_weekly.ps1"

if (-not (Test-Path $dailyScript)) {
    throw "Daily launcher script not found: $dailyScript"
}

if (-not (Test-Path $weeklyScript)) {
    throw "Weekly launcher script not found: $weeklyScript"
}

$userId = "$env:USERDOMAIN\$env:USERNAME"
$principal = New-ScheduledTaskPrincipal -UserId $userId -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable:$false

$dailyTrigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 3:00PM
$weeklyTrigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Friday -At 3:30PM

$dailyArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$dailyScript`""
$weeklyArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$weeklyScript`""

if (-not [string]::IsNullOrWhiteSpace($PythonPath)) {
    $dailyArgs += " -PythonPath `"$PythonPath`""
    $weeklyArgs += " -PythonPath `"$PythonPath`""
}

$dailyAction = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $dailyArgs
$weeklyAction = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $weeklyArgs

$dailyTaskName = "$TaskPrefix-DailyPrompt"
$weeklyTaskName = "$TaskPrefix-WeeklySummary"

$dailyParams = @{
    TaskName    = $dailyTaskName
    Action      = $dailyAction
    Trigger     = $dailyTrigger
    Principal   = $principal
    Settings    = $settings
    Description = "Launches the Weekly CR daily prompt at 3:00 PM on workdays."
    Force       = $true
}

$weeklyParams = @{
    TaskName    = $weeklyTaskName
    Action      = $weeklyAction
    Trigger     = $weeklyTrigger
    Principal   = $principal
    Settings    = $settings
    Description = "Launches the Weekly CR summary window at 3:30 PM on Friday."
    Force       = $true
}

Register-ScheduledTask @dailyParams | Out-Null
Register-ScheduledTask @weeklyParams | Out-Null

Write-Host "Scheduled tasks created/updated:" -ForegroundColor Green
Write-Host "- $dailyTaskName" -ForegroundColor Cyan
Write-Host "- $weeklyTaskName" -ForegroundColor Cyan
