$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$InstallScript = Join-Path $ProjectRoot "scripts\install-season-task.ps1"
$RunScript = Join-Path $ProjectRoot "scripts\run-season-cycle.ps1"
$StartScript = Join-Path $ProjectRoot "scripts\start.ps1"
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
    $dataDirectory = Join-Path $workspace "backend\data"
    New-Item -ItemType Directory -Path $dataDirectory, $pythonDirectory -Force | Out-Null
    New-Item -ItemType File -Path (Join-Path $pythonDirectory "python.exe") -Force | Out-Null
    New-Item -ItemType File -Path (Join-Path $dataDirectory "f1_fantasy.db") -Force | Out-Null
    New-Item -ItemType Directory -Path (Join-Path $workspace "scripts") -Force | Out-Null
    New-Item -ItemType File -Path (Join-Path $workspace "scripts\run-season-cycle.ps1") -Force | Out-Null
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
        Assert-True ($command -match [regex]::Escape((Join-Path $workspace "scripts\run-season-cycle.ps1"))) "wrapper must use the fixed season-cycle entry point"
        Assert-True ($command -match [regex]::Escape((Join-Path $workspace "backend\data\f1_fantasy.db"))) "wrapper must explicitly select the canonical database"
        Assert-True ($command -match "-Season 2026 -Trigger scheduled -DatabasePath") "wrapper must pass the scheduled season-cycle options"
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

function Test-InstallWrapperConvertsChildThrowToOneStartupNotification {
    $workspace = New-TestWorkspace
    $markerPath = Join-Path $workspace "notification.txt"
    Set-Content -LiteralPath (Join-Path $workspace "scripts\run-season-cycle.ps1") -Value 'throw "simulated child failure"'
    $quotedMarkerPath = "'" + $markerPath.Replace("'", "''") + "'"
    Set-Content -LiteralPath (Join-Path $workspace "scripts\notify-season-failure.ps1") -Value "param([string]`$Message)`nAdd-Content -LiteralPath $quotedMarkerPath -Value `$Message"
    $global:action = $null
    function New-ScheduledTaskAction { param($Execute, $Argument) $global:action = [pscustomobject]@{ Execute = $Execute; Argument = $Argument }; return $global:action }
    function New-ScheduledTaskTrigger { [pscustomobject]@{} }
    function New-ScheduledTaskPrincipal { [pscustomobject]@{} }
    function New-ScheduledTaskSettingsSet { [pscustomobject]@{} }
    function New-ScheduledTask { [pscustomobject]@{} }
    function Register-ScheduledTask {}

    try {
        & $InstallScript -WorkspacePath $workspace -Season 2026
        $encoded = ($global:action.Argument -split "-EncodedCommand ", 2)[1]
        $process = Start-Process -FilePath "powershell.exe" -ArgumentList "-NoProfile", "-NonInteractive", "-EncodedCommand", $encoded -Wait -PassThru -WindowStyle Hidden
        $notifications = @(Get-Content -LiteralPath $markerPath)

        Assert-True ($process.ExitCode -eq 2) "scheduled wrapper must convert a child throw to exit code 2"
        Assert-True ($notifications.Count -eq 1) "scheduled wrapper must send exactly one startup notification"
        Assert-True ($notifications[0] -match "exit code 2") "startup notification must include exit code 2"
    }
    finally {
        Remove-Item -LiteralPath $workspace -Recurse -Force -ErrorAction SilentlyContinue
        Remove-Item Function:\New-ScheduledTaskAction, Function:\New-ScheduledTaskTrigger, Function:\New-ScheduledTaskPrincipal, Function:\New-ScheduledTaskSettingsSet, Function:\New-ScheduledTask, Function:\Register-ScheduledTask -ErrorAction SilentlyContinue
    }
}

function Test-RunCycleShowsCanonicalWorktreeDatabase {
    $gitCommonDirectory = (& git -C $ProjectRoot rev-parse --path-format=absolute --git-common-dir).Trim()
    $expectedDatabase = Join-Path (Split-Path -Parent $gitCommonDirectory) "backend\data\f1_fantasy.db"

    $configuration = @(& $RunScript -ShowConfiguration)

    Assert-True ($configuration -contains "Database path: $expectedDatabase") "run wrapper must default to the Git common-dir database"
}

function Test-RunCycleDryRunDoesNotTouchDatabase {
    $databasePath = Join-Path ([IO.Path]::GetTempPath()) ("f1-season-cycle-" + [guid]::NewGuid() + ".db")
    $hadDatabaseUrl = Test-Path Env:F1FH_DATABASE_URL
    $previousDatabaseUrl = $env:F1FH_DATABASE_URL

    try {
        $output = @(& $RunScript -Season 2026 -Trigger manual -DryRun -DatabasePath $databasePath)
        Assert-True ($LASTEXITCODE -eq 0) "run wrapper dry-run must succeed"
        Assert-True (($output -join "`n") -match "dry-run candidates") "run wrapper must invoke the CLI dry-run"
        Assert-True (-not (Test-Path -LiteralPath $databasePath)) "dry-run must not create or migrate the selected database"
        if ($hadDatabaseUrl) {
            Assert-True ($env:F1FH_DATABASE_URL -eq $previousDatabaseUrl) "run wrapper must restore the previous database environment"
        }
        else {
            Assert-True (-not (Test-Path Env:F1FH_DATABASE_URL)) "run wrapper must not leak the database environment"
        }
    }
    finally {
        Remove-Item -LiteralPath $databasePath -Force -ErrorAction SilentlyContinue
    }
}

function Test-RunCycleExplicitDatabaseDoesNotRequireGit {
    $databasePath = Join-Path ([IO.Path]::GetTempPath()) ("f1-season-cycle-no-git-" + [guid]::NewGuid() + ".db")
    function global:git { throw "git must not be called" }

    try {
        & $RunScript -Season 2026 -DryRun -DatabasePath $databasePath | Out-Null

        Assert-True ($LASTEXITCODE -eq 0) "explicit database dry-run must not depend on Git"
        Assert-True (-not (Test-Path -LiteralPath $databasePath)) "explicit dry-run must remain read-only"
    }
    finally {
        Remove-Item Function:\git -ErrorAction SilentlyContinue
    }
}

function Test-RunCycleStopsWhenMigrationFails {
    $databasePath = Join-Path ([IO.Path]::GetTempPath()) ("f1-season-cycle-invalid-" + [guid]::NewGuid() + ".db")
    Set-Content -LiteralPath $databasePath -Value "not a sqlite database"

    try {
        $output = @(& $RunScript -Season 2026 -Trigger manual -DatabasePath $databasePath 2>&1)
        $exitCode = $LASTEXITCODE

        Assert-True ($exitCode -eq 2) "run wrapper must classify migration failure as a startup failure"
        Assert-True (-not (($output -join "`n") -match "season run")) "run wrapper must not invoke the season CLI after migration failure"
    }
    finally {
        Remove-Item -LiteralPath $databasePath -Force -ErrorAction SilentlyContinue
    }
}

function Test-StartShowsCanonicalWorktreeDatabase {
    $gitCommonDirectory = (& git -C $ProjectRoot rev-parse --path-format=absolute --git-common-dir).Trim()
    $expectedDatabase = Join-Path (Split-Path -Parent $gitCommonDirectory) "backend\data\f1_fantasy.db"

    $configuration = @(& $StartScript -ShowConfiguration)

    Assert-True ($configuration -contains "Database path: $expectedDatabase") "start wrapper must default to the Git common-dir database"
}

function Test-StartMigratesBeforeBackendLaunch {
    $source = Get-Content -LiteralPath $StartScript -Raw
    $migrationPosition = $source.IndexOf('& $PythonPath -m alembic upgrade head')
    $backendPosition = $source.IndexOf('$Backend = Start-Process')

    Assert-True ($migrationPosition -ge 0) "start wrapper must run the database migration"
    Assert-True ($backendPosition -gt $migrationPosition) "start wrapper must migrate before launching the backend"
}

Test-InstallRegistersAnInteractiveLimitedTask
Test-InstallWhatIfDoesNotRegister
Test-InstallWrapperConvertsChildThrowToOneStartupNotification
Test-UninstallRemovesTheFixedTaskIdempotently
Test-NotificationWhatIfAvoidsTheWindowsToastApi
Test-InstallRejectsUnsupportedSeason
Test-InstallRejectsRelativeWorkspacePath
Test-RunCycleShowsCanonicalWorktreeDatabase
Test-RunCycleDryRunDoesNotTouchDatabase
Test-RunCycleExplicitDatabaseDoesNotRequireGit
Test-RunCycleStopsWhenMigrationFails
Test-StartShowsCanonicalWorktreeDatabase
Test-StartMigratesBeforeBackendLaunch
Write-Host "season task behavior tests passed"
