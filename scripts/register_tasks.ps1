param(
    [string]$TaskPrefix = "WeeklyCR",
    [string]$PythonPath = ""
)

$ErrorActionPreference = "Stop"

$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$dailyScript     = Join-Path $scriptRoot "run_daily.ps1"
$weeklyScript    = Join-Path $scriptRoot "run_weekly.ps1"
$autoDailyScript = Join-Path $scriptRoot "run_auto_daily.ps1"
$standupScript   = Join-Path $scriptRoot "run_standup.ps1"

if (-not (Test-Path $dailyScript))     { throw "Script introuvable: $dailyScript" }
if (-not (Test-Path $weeklyScript))    { throw "Script introuvable: $weeklyScript" }
if (-not (Test-Path $autoDailyScript)) { throw "Script introuvable: $autoDailyScript" }
if (-not (Test-Path $standupScript))   { throw "Script introuvable: $standupScript" }

$userId    = "$env:USERDOMAIN\$env:USERNAME"
$principal = New-ScheduledTaskPrincipal -UserId $userId -LogonType Interactive -RunLevel Limited
$settings  = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable:$false

$autoDailyArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$autoDailyScript`""
$standupArgs   = "-NoProfile -ExecutionPolicy Bypass -File `"$standupScript`" -Weekly"
$dailyArgs     = "-NoProfile -ExecutionPolicy Bypass -File `"$dailyScript`""
$weeklyArgs    = "-NoProfile -ExecutionPolicy Bypass -File `"$weeklyScript`""

if (-not [string]::IsNullOrWhiteSpace($PythonPath)) {
    $autoDailyArgs += " -PythonPath `"$PythonPath`""
    $standupArgs   += " -PythonPath `"$PythonPath`""
    $dailyArgs     += " -PythonPath `"$PythonPath`""
    $weeklyArgs    += " -PythonPath `"$PythonPath`""
}

# --- WeeklyCR-AutoDaily : lun-ven 09h00 (lit commits d'hier + standup du matin) ---
$p1 = @{
    TaskName    = "$TaskPrefix-AutoDaily"
    Action      = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $autoDailyArgs
    Trigger     = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 9:00AM
    Principal   = $principal
    Settings    = $settings
    Description = "Lit les commits git d'hier et affiche le standup du matin (lun-ven 09h00)."
    Force       = $true
}
Register-ScheduledTask @p1 | Out-Null

# --- WeeklyCR-FridayStandup : vendredi 15h00 (recap de toute la semaine) ---
$p2 = @{
    TaskName    = "$TaskPrefix-FridayStandup"
    Action      = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $standupArgs
    Trigger     = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Friday -At 3:00PM
    Principal   = $principal
    Settings    = $settings
    Description = "Affiche le recap hebdomadaire le vendredi a 15h00."
    Force       = $true
}
Register-ScheduledTask @p2 | Out-Null

# --- WeeklyCR-DailyPrompt : lun-ven 15h00 (saisie manuelle) ---
$p3 = @{
    TaskName    = "$TaskPrefix-DailyPrompt"
    Action      = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $dailyArgs
    Trigger     = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 3:00PM
    Principal   = $principal
    Settings    = $settings
    Description = "Saisie manuelle des taches du jour (lun-ven 15h00)."
    Force       = $true
}
Register-ScheduledTask @p3 | Out-Null

# --- WeeklyCR-WeeklySummary : vendredi 15h30 (rapport markdown) ---
$p4 = @{
    TaskName    = "$TaskPrefix-WeeklySummary"
    Action      = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $weeklyArgs
    Trigger     = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Friday -At 3:30PM
    Principal   = $principal
    Settings    = $settings
    Description = "Genere le rapport markdown .md le vendredi a 15h30."
    Force       = $true
}
Register-ScheduledTask @p4 | Out-Null

Write-Host ""
Write-Host "Taches planifiees creees avec succes :" -ForegroundColor Green
Write-Host "  - WeeklyCR-AutoDaily      lun-ven  09h00  (standup automatique du matin)" -ForegroundColor Cyan
Write-Host "  - WeeklyCR-FridayStandup  vendredi 15h00  (recap de la semaine)" -ForegroundColor Cyan
Write-Host "  - WeeklyCR-DailyPrompt    lun-ven  15h00  (saisie manuelle)" -ForegroundColor Cyan
Write-Host "  - WeeklyCR-WeeklySummary  vendredi 15h30  (rapport markdown)" -ForegroundColor Cyan
Write-Host ""
