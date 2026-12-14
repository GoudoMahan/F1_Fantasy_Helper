[CmdletBinding()]
param(
    [string]$DatabasePath,
    [switch]$ShowConfiguration,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$GitCommonDirectoryOutput = @(& git -C $ProjectRoot rev-parse --path-format=absolute --git-common-dir)
$GitCommonDirectoryExitCode = $LASTEXITCODE
if ($GitCommonDirectoryExitCode -ne 0 -or $GitCommonDirectoryOutput.Count -ne 1 -or [string]::IsNullOrWhiteSpace($GitCommonDirectoryOutput[0])) {
    throw "Unable to resolve the Git common directory."
}
$GitCommonDirectory = $GitCommonDirectoryOutput[0].Trim()
$CanonicalProjectRoot = Split-Path -Parent $GitCommonDirectory
$PythonPath = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$BackendPath = Join-Path $ProjectRoot "backend"
$FrontendPath = Join-Path $ProjectRoot "frontend"
$VitePath = Join-Path $FrontendPath "node_modules\vite\bin\vite.js"

if ([string]::IsNullOrWhiteSpace($DatabasePath)) {
    $DatabasePath = Join-Path $CanonicalProjectRoot "backend\data\f1_fantasy.db"
}
if (-not (Test-Path -LiteralPath $DatabasePath -PathType Leaf)) {
    throw "Selected database does not exist: $DatabasePath"
}
$DatabasePath = (Resolve-Path -LiteralPath $DatabasePath).Path
$DatabaseUrl = "sqlite+pysqlite:///" + ($DatabasePath -replace "\\", "/")

if ($ShowConfiguration) {
    Write-Output "Project root: $CanonicalProjectRoot"
    Write-Output "Database path: $DatabasePath"
    return
}

function Assert-Dependencies {
    if (-not (Test-Path -LiteralPath $PythonPath)) {
        throw "Python environment not found. Complete the README setup first."
    }
    if (-not (Test-Path -LiteralPath $VitePath)) {
        throw "Frontend dependencies not found. Run npm install in frontend."
    }
}

function Test-LocalPort([int]$Port) {
    $Client = [Net.Sockets.TcpClient]::new()
    try {
        $Task = $Client.ConnectAsync("127.0.0.1", $Port)
        return $Task.Wait(250) -and $Client.Connected
    }
    catch {
        return $false
    }
    finally {
        $Client.Dispose()
    }
}

function Wait-ForPort([int]$Port) {
    foreach ($Attempt in 1..40) {
        if (Test-LocalPort -Port $Port) {
            return
        }
        Start-Sleep -Milliseconds 250
    }
    throw "Local port $Port did not start in time."
}

Assert-Dependencies
foreach ($Port in 8000, 5173) {
    if (Test-LocalPort -Port $Port) {
        throw "Port $Port is already in use. Stop the existing instance first."
    }
}

$Backend = $null
$Frontend = $null
try {
    $HadDatabaseUrl = Test-Path Env:F1FH_DATABASE_URL
    $PreviousDatabaseUrl = $env:F1FH_DATABASE_URL
    try {
        $env:F1FH_DATABASE_URL = $DatabaseUrl
        Push-Location $BackendPath
        try {
            & $PythonPath -m alembic upgrade head
            if ($LASTEXITCODE -ne 0) {
                throw "Database migration failed with exit code $LASTEXITCODE."
            }
        }
        finally {
            Pop-Location
        }
        $Backend = Start-Process -FilePath $PythonPath `
            -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
            -WorkingDirectory $BackendPath -WindowStyle Hidden -PassThru
    }
    finally {
        if ($HadDatabaseUrl) {
            $env:F1FH_DATABASE_URL = $PreviousDatabaseUrl
        }
        else {
            Remove-Item Env:F1FH_DATABASE_URL -ErrorAction SilentlyContinue
        }
    }

    $Frontend = Start-Process -FilePath "node.exe" `
        -ArgumentList ('"' + $VitePath + '"'), "--host", "127.0.0.1", "--port", "5173", "--strictPort" `
        -WorkingDirectory $FrontendPath -WindowStyle Hidden -PassThru
    Wait-ForPort -Port 8000
    Wait-ForPort -Port 5173
    if (-not $NoBrowser) {
        Start-Process "http://127.0.0.1:5173"
    }
    Write-Host "F1 Fantasy Helper is running. Press Ctrl+C to stop."
    while ($true) {
        Start-Sleep -Seconds 1
    }
}
finally {
    if ($null -ne $Frontend) {
        Stop-Process -Id $Frontend.Id -Force -ErrorAction SilentlyContinue
    }
    if ($null -ne $Backend) {
        Stop-Process -Id $Backend.Id -Force -ErrorAction SilentlyContinue
    }
}
