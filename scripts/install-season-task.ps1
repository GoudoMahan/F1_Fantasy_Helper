[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = "Medium")]
param(
    [ValidateSet(2026)]
    [int]$Season = 2026,

    [ValidateNotNullOrEmpty()]
    [string]$WorkspacePath = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Stop"
$TaskName = "F1FantasyHelper-Season-2026"

if (-not [IO.Path]::IsPathRooted($WorkspacePath)) {
    throw "WorkspacePath must be an absolute path."
}

$resolvedWorkspace = (Resolve-Path -LiteralPath $WorkspacePath).Path
$backendPath = Join-Path $resolvedWorkspace "backend"
$pythonPath = Join-Path $resolvedWorkspace ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $backendPath -PathType Container)) {
    throw "Backend directory not found: $backendPath"
}
if (-not (Test-Path -LiteralPath $pythonPath -PathType Leaf)) {
    throw "Python environment not found: $pythonPath. Complete the README setup first."
}

$quotedBackendPath = "'" + $backendPath.Replace("'", "''") + "'"
$quotedPythonPath = "'" + $pythonPath.Replace("'", "''") + "'"
$notificationPath = Join-Path $resolvedWorkspace "scripts\notify-season-failure.ps1"
$quotedNotificationPath = "'" + $notificationPath.Replace("'", "''") + "'"
$wrapperCommand = @"
Set-Location -LiteralPath $quotedBackendPath
& $quotedPythonPath -m app.jobs.season_cycle --season 2026 --trigger scheduled
`$exitCode = `$LASTEXITCODE
if (`$exitCode -ne 0 -and `$exitCode -ne 1) {
    & $quotedNotificationPath -Message "Season 2026 scheduled run failed (exit code `$exitCode)."
}
exit `$exitCode
"@
$encodedCommand = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($wrapperCommand))

$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand $encodedCommand"
$triggers = foreach ($hour in 0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22) {
    New-ScheduledTaskTrigger -Daily -At ([datetime]::Today.AddHours($hour))
}
$currentUser = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $currentUser -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew
$task = New-ScheduledTask -Action $action -Trigger $triggers -Principal $principal -Settings $settings

if ($PSCmdlet.ShouldProcess($TaskName, "register or replace the scheduled season cycle")) {
    Register-ScheduledTask -TaskName $TaskName -InputObject $task -Force | Out-Null
    Write-Host "Installed scheduled task $TaskName for the current interactive user."
}
