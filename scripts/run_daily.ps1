param(
    [string]$PythonPath = "",
    [string]$TargetDate = "",
    [switch]$Wait,
    [ValidateSet("ConsoleHost", "WindowsTerminal")]
    [string]$TerminalHost = "ConsoleHost"
)

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

if ([string]::IsNullOrWhiteSpace($PythonPath)) {
    $venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
    if (Test-Path $venvPython) {
        $PythonPath = $venvPython
    } else {
        $PythonPath = "python"
    }
}

$repoRootEscaped = $repoRoot -replace "'", "''"
$pythonEscaped = $PythonPath -replace "'", "''"

$dailyCommand = "& '$pythonEscaped' -m weekly_cr daily"
if (-not [string]::IsNullOrWhiteSpace($TargetDate)) {
    $targetDateEscaped = $TargetDate -replace "'", "''"
    $dailyCommand += " --date '$targetDateEscaped'"
}

$innerCommand = @"
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
Set-Location -LiteralPath '$repoRootEscaped'
try {
    $dailyCommand
} catch {
    Write-Host ''
    Write-Host 'Weekly CR daily prompt failed.' -ForegroundColor Red
    Write-Host $_ -ForegroundColor Red
} finally {
    Write-Host ''
    Read-Host 'Press Enter to close'
}
"@
$encodedCommand = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($innerCommand))
$powershellArgs = @(
    "-NoLogo",
    "-NoProfile",
    "-ExecutionPolicy",
    "Bypass",
    "-EncodedCommand",
    $encodedCommand
)

$windowsTerminal = $null
if (-not $Wait -and $TerminalHost -eq "WindowsTerminal") {
    $windowsTerminal = Get-Command "wt.exe" -ErrorAction SilentlyContinue
    if (-not $windowsTerminal) {
        Write-Warning "wt.exe was not found. Falling back to a standalone PowerShell window."
    }
}

$useWindowsTerminal = $windowsTerminal -ne $null

if ($useWindowsTerminal) {
    $terminalArgs = @("new-window", "powershell.exe") + $powershellArgs
    $process = Start-Process -FilePath $windowsTerminal.Source -PassThru -ArgumentList $terminalArgs
} else {
    $process = Start-Process -FilePath "powershell.exe" -PassThru -ArgumentList $powershellArgs
}

if ($Wait) {
    $process | Wait-Process
}
