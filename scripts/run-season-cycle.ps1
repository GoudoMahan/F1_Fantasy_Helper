[CmdletBinding()]
param(
    [ValidateSet(2026)]
    [int]$Season = 2026,

    [ValidateSet("scheduled", "manual", "retry")]
    [string]$Trigger = "manual",

    [Nullable[int]]$RetryRun,

    [switch]$DryRun,

    [string]$DatabasePath,

    [switch]$ShowConfiguration
)

$ErrorActionPreference = "Stop"
$HadDatabaseUrl = Test-Path Env:F1FH_DATABASE_URL
$PreviousDatabaseUrl = $env:F1FH_DATABASE_URL
$DatabaseEnvironmentChanged = $false
$LocationPushed = $false
$ExitCode = 2
try {
    $ProjectRoot = Split-Path -Parent $PSScriptRoot
    $BackendPath = Join-Path $ProjectRoot "backend"
    $PythonPath = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if ([string]::IsNullOrWhiteSpace($DatabasePath)) {
        $GitCommonDirectoryOutput = @(& git -C $ProjectRoot rev-parse --path-format=absolute --git-common-dir)
        if ($LASTEXITCODE -ne 0 -or $GitCommonDirectoryOutput.Count -ne 1 -or [string]::IsNullOrWhiteSpace($GitCommonDirectoryOutput[0])) {
            throw "Unable to resolve the Git common directory."
        }
        $CanonicalProjectRoot = Split-Path -Parent $GitCommonDirectoryOutput[0].Trim()
        $DatabasePath = Join-Path $CanonicalProjectRoot "backend\data\f1_fantasy.db"
    }
    else {
        $CanonicalProjectRoot = $ProjectRoot
    }
    $DatabasePath = [IO.Path]::GetFullPath($DatabasePath)
    $DatabaseUrl = "sqlite+pysqlite:///" + ($DatabasePath -replace "\\", "/")

    if ($ShowConfiguration) {
        Write-Output "Project root: $CanonicalProjectRoot"
        Write-Output "Database path: $DatabasePath"
        $ExitCode = 0
        return
    }
    if (-not (Test-Path -LiteralPath $PythonPath -PathType Leaf)) {
        throw "Python environment not found: $PythonPath. Complete the README setup first."
    }
    if (-not $DryRun -and -not (Test-Path -LiteralPath $DatabasePath -PathType Leaf)) {
        throw "Selected database does not exist: $DatabasePath"
    }

    $CycleArguments = @("-m", "app.jobs.season_cycle", "--season", "$Season", "--trigger", $Trigger)
    if ($null -ne $RetryRun) {
        $CycleArguments += "--retry-run", "$RetryRun"
    }
    if ($DryRun) {
        $CycleArguments += "--dry-run"
    }

    $env:F1FH_DATABASE_URL = $DatabaseUrl
    $DatabaseEnvironmentChanged = $true
    Push-Location $BackendPath
    $LocationPushed = $true
    if ($DryRun) {
        & $PythonPath @CycleArguments
        $ExitCode = $LASTEXITCODE
    }
    else {
        & $PythonPath -m alembic upgrade head
        if ($LASTEXITCODE -eq 0) {
            & $PythonPath @CycleArguments
            $ExitCode = $LASTEXITCODE
        }
    }
}
catch {
    Write-Warning "Season cycle startup failed: $($_.Exception.Message)"
    $ExitCode = 2
}
finally {
    if ($LocationPushed) {
        Pop-Location
    }
    if ($DatabaseEnvironmentChanged) {
        if ($HadDatabaseUrl) {
            $env:F1FH_DATABASE_URL = $PreviousDatabaseUrl
        }
        else {
            Remove-Item Env:F1FH_DATABASE_URL -ErrorAction SilentlyContinue
        }
    }
    $global:LASTEXITCODE = $ExitCode
}
