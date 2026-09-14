[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = "Medium")]
param(
    [ValidateSet(2026)]
    [int]$Season = 2026,

    [ValidateNotNullOrEmpty()]
    [string]$WorkspacePath = (Split-Path -Parent $PSScriptRoot),

    [string]$DatabasePath
)

$ErrorActionPreference = "Stop"
$TaskName = "F1FantasyHelper-Season-2026"

if (-not [IO.Path]::IsPathRooted($WorkspacePath)) {
    throw "WorkspacePath must be an absolute path."
}

$resolvedWorkspace = (Resolve-Path -LiteralPath $WorkspacePath).Path
$backendPath = Join-Path $resolvedWorkspace "backend"
$pythonPath = Join-Path $resolvedWorkspace ".venv\Scripts\python.exe"
$runScriptPath = Join-Path $resolvedWorkspace "scripts\run-season-cycle.ps1"

if ([string]::IsNullOrWhiteSpace($DatabasePath)) {
    $gitTopLevelOutput = @(& git -C $resolvedWorkspace rev-parse --path-format=absolute --show-toplevel 2>$null)
    $gitTopLevelExitCode = $LASTEXITCODE
    $gitCommonDirectoryOutput = @(& git -C $resolvedWorkspace rev-parse --path-format=absolute --git-common-dir 2>$null)
    $gitCommonDirectoryExitCode = $LASTEXITCODE
    $isWorkspaceRoot = $gitTopLevelExitCode -eq 0 -and $gitTopLevelOutput.Count -eq 1 -and $gitTopLevelOutput[0].Trim() -eq $resolvedWorkspace
    if ($isWorkspaceRoot -and $gitCommonDirectoryExitCode -eq 0 -and $gitCommonDirectoryOutput.Count -eq 1 -and -not [string]::IsNullOrWhiteSpace($gitCommonDirectoryOutput[0])) {
        $canonicalWorkspace = Split-Path -Parent $gitCommonDirectoryOutput[0].Trim()
    }
    else {
        $canonicalWorkspace = $resolvedWorkspace
    }
    $DatabasePath = Join-Path $canonicalWorkspace "backend\data\f1_fantasy.db"
}

if (-not (Test-Path -LiteralPath $backendPath -PathType Container)) {
    throw "Backend directory not found: $backendPath"
}
if (-not (Test-Path -LiteralPath $pythonPath -PathType Leaf)) {
    throw "Python environment not found: $pythonPath. Complete the README setup first."
}
if (-not (Test-Path -LiteralPath $runScriptPath -PathType Leaf)) {
    throw "Season cycle wrapper not found: $runScriptPath"
}
if (-not (Test-Path -LiteralPath $DatabasePath -PathType Leaf)) {
    throw "Selected database does not exist: $DatabasePath"
}
$DatabasePath = (Resolve-Path -LiteralPath $DatabasePath).Path

$quotedBackendPath = "'" + $backendPath.Replace("'", "''") + "'"
$quotedRunScriptPath = "'" + $runScriptPath.Replace("'", "''") + "'"
$quotedDatabasePath = "'" + $DatabasePath.Replace("'", "''") + "'"
$notificationPath = Join-Path $resolvedWorkspace "scripts\notify-season-failure.ps1"
$quotedNotificationPath = "'" + $notificationPath.Replace("'", "''") + "'"
$wrapperCommand = @"
Set-Location -LiteralPath $quotedBackendPath
try {
    & $quotedRunScriptPath -Season 2026 -Trigger scheduled -DatabasePath $quotedDatabasePath
    `$exitCode = `$LASTEXITCODE
}
catch {
    `$exitCode = 2
}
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
