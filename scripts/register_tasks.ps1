param(
    [string]$TaskPrefix = "WeeklyCR",
    [string]$PythonPath = ""
)

$ErrorActionPreference = "Stop"

$scriptRoot   = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot     = (Resolve-Path (Join-Path $scriptRoot "..")).Path
$configFile   = Join-Path $repoRoot "config\settings.json"

$dailyScript     = Join-Path $scriptRoot "run_daily.ps1"
$weeklyScript    = Join-Path $scriptRoot "run_weekly.ps1"
$autoDailyScript = Join-Path $scriptRoot "run_auto_daily.ps1"
$standupScript   = Join-Path $scriptRoot "run_standup.ps1"

if (-not (Test-Path $dailyScript))     { throw "Script introuvable: $dailyScript" }
if (-not (Test-Path $weeklyScript))    { throw "Script introuvable: $weeklyScript" }
if (-not (Test-Path $autoDailyScript)) { throw "Script introuvable: $autoDailyScript" }
if (-not (Test-Path $standupScript))   { throw "Script introuvable: $standupScript" }

# --- Lire les heures depuis settings.json ---
$dailyTime  = "09:00"   # auto-daily standup du matin
$manualTime = "15:00"   # saisie manuelle
$weeklyTime = "15:30"   # rapport markdown vendredi
$fridayTime = "15:00"   # recap hebdo vendredi

if (Test-Path $configFile) {
    $cfg = Get-Content $configFile -Raw | ConvertFrom-Json
    if ($cfg.PSObject.Properties["auto_daily_time"])   { $dailyTime  = $cfg.auto_daily_time }
    if ($cfg.PSObject.Properties["daily_prompt_time"]) { $manualTime = $cfg.daily_prompt_time }
    if ($cfg.PSObject.Properties["weekly_report_time"]){ $weeklyTime = $cfg.weekly_report_time }
    if ($cfg.PSObject.Properties["friday_standup_time"]){ $fridayTime = $cfg.friday_standup_time }
    Write-Host "Heures lues depuis settings.json :" -ForegroundColor DarkGray
    Write-Host "  auto_daily_time    = $dailyTime" -ForegroundColor DarkGray
    Write-Host "  daily_prompt_time  = $manualTime" -ForegroundColor DarkGray
    Write-Host "  weekly_report_time = $weeklyTime" -ForegroundColor DarkGray
    Write-Host "  friday_standup_time = $fridayTime" -ForegroundColor DarkGray
}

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

# --- WeeklyCR-AutoDaily : standup automatique du matin ---
$p1 = @{
    TaskName    = "$TaskPrefix-AutoDaily"
    Action      = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $autoDailyArgs
    Trigger     = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At $dailyTime
    Principal   = $principal
    Settings    = $settings
    Description = "Lit les commits git d'hier et affiche le standup du matin (lun-ven $dailyTime)."
    Force       = $true
}
Register-ScheduledTask @p1 | Out-Null

# --- WeeklyCR-FridayStandup : recap hebdo vendredi ---
$p2 = @{
    TaskName    = "$TaskPrefix-FridayStandup"
    Action      = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $standupArgs
    Trigger     = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Friday -At $fridayTime
    Principal   = $principal
    Settings    = $settings
    Description = "Affiche le recap hebdomadaire le vendredi a $fridayTime."
    Force       = $true
}
Register-ScheduledTask @p2 | Out-Null

# --- WeeklyCR-DailyPrompt : saisie manuelle ---
$p3 = @{
    TaskName    = "$TaskPrefix-DailyPrompt"
    Action      = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $dailyArgs
    Trigger     = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At $manualTime
    Principal   = $principal
    Settings    = $settings
    Description = "Saisie manuelle des taches du jour (lun-ven $manualTime)."
    Force       = $true
}
Register-ScheduledTask @p3 | Out-Null

# --- WeeklyCR-WeeklySummary : rapport markdown vendredi ---
$p4 = @{
    TaskName    = "$TaskPrefix-WeeklySummary"
    Action      = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $weeklyArgs
    Trigger     = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Friday -At $weeklyTime
    Principal   = $principal
    Settings    = $settings
    Description = "Genere le rapport markdown .md le vendredi a $weeklyTime."
    Force       = $true
}
Register-ScheduledTask @p4 | Out-Null

Write-Host ""
Write-Host "Taches planifiees creees avec succes :" -ForegroundColor Green
Write-Host "  - WeeklyCR-AutoDaily      lun-ven  $dailyTime   (standup automatique du matin)" -ForegroundColor Cyan
Write-Host "  - WeeklyCR-FridayStandup  vendredi $fridayTime   (recap de la semaine)" -ForegroundColor Cyan
Write-Host "  - WeeklyCR-DailyPrompt    lun-ven  $manualTime   (saisie manuelle)" -ForegroundColor Cyan
Write-Host "  - WeeklyCR-WeeklySummary  vendredi $weeklyTime  (rapport markdown)" -ForegroundColor Cyan
Write-Host ""
Write-Host "Pour changer les heures : modifie config/settings.json puis relance ce script." -ForegroundColor DarkYellow
Write-Host ""
