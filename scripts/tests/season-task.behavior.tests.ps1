$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$InstallScript = Join-Path $ProjectRoot "scripts\install-season-task.ps1"
$UninstallScript = Join-Path $ProjectRoot "scripts\uninstall-season-task.ps1"
$NotificationScript = Join-Path $ProjectRoot "scripts\notify-season-failure.ps1"

function Assert-True([bool]$Condition, [string]$Message) {
    if (-not $Condition) {
        throw $Message
    }
}

function New-TestWorkspace {
    $workspace = Join-Path ([IO.Path]::GetTempPath()) ("f1-season-task-" + [guid]::NewGuid())
    $pythonDirectory = Join-Path $workspace ".venv\Scripts"
    New-Item -ItemType Directory -Path (Join-Path $workspace "backend"), $pythonDirectory -Force | Out-Null
    New-Item -ItemType File -Path (Join-Path $pythonDirectory "python.exe") -Force | Out-Null
    return $workspace
}

function Test-InstallRegistersAnInteractiveLimitedTask {
    $workspace = New-TestWorkspace
    $global:registered = $null
    $global:action = $null
    $global:principal = $null
    $global:triggers = @()
    $global:settings = $null

    function New-ScheduledTaskAction { param($Execute, $Argument) $global:action = [pscustomobject]@{ Execute = $Execute; Argument = $Argument }; return $global:action }
    function New-ScheduledTaskTrigger { param([switch]$Daily, $At) $trigger = [pscustomobject]@{ Daily = $Daily; At = $At }; $global:triggers += $trigger; return $trigger }
    function New-ScheduledTaskPrincipal { param($UserId, $LogonType, $RunLevel) $global:principal = [pscustomobject]@{ UserId = $UserId; LogonType = $LogonType; RunLevel = $RunLevel }; return $global:principal }
    function New-ScheduledTaskSettingsSet { param([switch]$StartWhenAvailable, $MultipleInstances) $global:settings = [pscustomobject]@{ StartWhenAvailable = $StartWhenAvailable; MultipleInstances = $MultipleInstances }; return $global:settings }
    function New-ScheduledTask { param($Action, $Trigger, $Principal, $Settings) return [pscustomobject]@{ Action = $Action; Trigger = $Trigger; Principal = $Principal; Settings = $Settings } }
    function Register-ScheduledTask { param($TaskName, $InputObject, [switch]$Force) $global:registered = [pscustomobject]@{ TaskName = $TaskName; InputObject = $InputObject; Force = $Force } }

    try {
        & $InstallScript -WorkspacePath $workspace -Season 2026

        Assert-True ($global:registered.TaskName -eq "F1FantasyHelper-Season-2026") "installer did not use the fixed task name"
        Assert-True ($global:registered.Force) "installer must be idempotent via -Force"
        Assert-True ($global:principal.LogonType -eq "Interactive") "task must use the current interactive logon token"
        Assert-True ($global:principal.RunLevel -eq "Limited") "task must run at limited privilege"
        Assert-True ($global:triggers.Count -eq 12) "task must have one daily trigger for every two-hour slot"
        foreach ($index in 0..11) {
            Assert-True ($global:triggers[$index].Daily) "every trigger must be daily"
            Assert-True ($global:triggers[$index].At.Hour -eq ($index * 2)) "daily triggers must be two hours apart"
        }
        Assert-True ($global:action.Execute -eq "powershell.exe") "task must use the hidden PowerShell wrapper"
        Assert-True ($global:action.Argument -match "-WindowStyle Hidden") "wrapper must request a hidden window"
        Assert-True ($global:action.Argument -match "-EncodedCommand") "wrapper must avoid interpolated shell command text"

        $encoded = ($global:action.Argument -split "-EncodedCommand ", 2)[1]
        $command = [Text.Encoding]::Unicode.GetString([Convert]::FromBase64String($encoded))
        Assert-True ($command -match [regex]::Escape((Join-Path $workspace "backend"))) "wrapper must set backend as the working directory"
        Assert-True ($command -match [regex]::Escape((Join-Path $workspace ".venv\Scripts\python.exe"))) "wrapper must use the project virtualenv Python"
        Assert-True ($command -match "-m app.jobs.season_cycle --season 2026 --trigger scheduled") "wrapper must use the scheduled season-cycle command"
        Assert-True ($command -match [regex]::Escape((Join-Path $workspace "scripts\notify-season-failure.ps1"))) "wrapper must notify the interactive user when the job fails"
        Assert-True ($command -match 'exitCode -ne 0 -and \$exitCode -ne 1') "wrapper must not duplicate terminal failure notifications"
    }
    finally {
        Remove-Item -LiteralPath $workspace -Recurse -Force -ErrorAction SilentlyContinue
        Remove-Item Function:\New-ScheduledTaskAction, Function:\New-ScheduledTaskTrigger, Function:\New-ScheduledTaskPrincipal, Function:\New-ScheduledTaskSettingsSet, Function:\New-ScheduledTask, Function:\Register-ScheduledTask -ErrorAction SilentlyContinue
    }
}

function Test-InstallWhatIfDoesNotRegister {
    $workspace = New-TestWorkspace
    $global:registerCalls = 0
    function Register-ScheduledTask { $global:registerCalls++ }
    function New-ScheduledTaskAction { [pscustomobject]@{} }
    function New-ScheduledTaskTrigger { [pscustomobject]@{} }
    function New-ScheduledTaskPrincipal { [pscustomobject]@{} }
    function New-ScheduledTaskSettingsSet { [pscustomobject]@{} }
    function New-ScheduledTask { [pscustomobject]@{} }

    try {
        & $InstallScript -WorkspacePath $workspace -Season 2026 -WhatIf
        Assert-True ($global:registerCalls -eq 0) "-WhatIf must not register a task"
    }
    finally {
        Remove-Item -LiteralPath $workspace -Recurse -Force -ErrorAction SilentlyContinue
        Remove-Item Function:\Register-ScheduledTask, Function:\New-ScheduledTaskAction, Function:\New-ScheduledTaskTrigger, Function:\New-ScheduledTaskPrincipal, Function:\New-ScheduledTaskSettingsSet, Function:\New-ScheduledTask -ErrorAction SilentlyContinue
    }
}

function Test-UninstallRemovesTheFixedTaskIdempotently {
    $global:unregistered = $null
    function Unregister-ScheduledTask { param($TaskName, [switch]$Confirm, $ErrorAction) $global:unregistered = [pscustomobject]@{ TaskName = $TaskName; Confirm = $Confirm; ErrorAction = $ErrorAction } }

    try {
        & $UninstallScript -Season 2026
        Assert-True ($global:unregistered.TaskName -eq "F1FantasyHelper-Season-2026") "uninstaller did not use the fixed task name"
        Assert-True ($global:unregistered.Confirm -eq $false) "uninstaller must be non-interactive"
        Assert-True ($global:unregistered.ErrorAction -eq "SilentlyContinue") "uninstaller must tolerate an absent task"
    }
    finally {
        Remove-Item Function:\Unregister-ScheduledTask -ErrorAction SilentlyContinue
    }
}

function Test-NotificationWhatIfAvoidsTheWindowsToastApi {
    & $NotificationScript -Message "test failure" -WhatIf
}

function Test-InstallRejectsUnsupportedSeason {
    $rejected = $false
    try {
        & $InstallScript -Season 2025 -WhatIf
    }
    catch {
        $rejected = $true
    }

    Assert-True $rejected "installer must reject seasons other than 2026"
}

function Test-InstallRejectsRelativeWorkspacePath {
    $rejected = $false
    try {
        & $InstallScript -WorkspacePath "." -WhatIf
    }
    catch {
        $rejected = $true
    }

    Assert-True $rejected "installer must reject a relative workspace path"
}

Test-InstallRegistersAnInteractiveLimitedTask
Test-InstallWhatIfDoesNotRegister
Test-UninstallRemovesTheFixedTaskIdempotently
Test-NotificationWhatIfAvoidsTheWindowsToastApi
Test-InstallRejectsUnsupportedSeason
Test-InstallRejectsRelativeWorkspacePath
Write-Host "season task behavior tests passed"
