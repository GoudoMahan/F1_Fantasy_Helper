$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonPath = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$BackendPath = Join-Path $ProjectRoot "backend"
$FrontendPath = Join-Path $ProjectRoot "frontend"
$VitePath = Join-Path $FrontendPath "node_modules\vite\bin\vite.js"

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

$Backend = Start-Process -FilePath $PythonPath `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $BackendPath -WindowStyle Hidden -PassThru
$Frontend = Start-Process -FilePath "node.exe" `
    -ArgumentList $VitePath, "--host", "127.0.0.1", "--port", "5173" `
    -WorkingDirectory $FrontendPath -WindowStyle Hidden -PassThru

try {
    Wait-ForPort -Port 8000
    Wait-ForPort -Port 5173
    Start-Process "http://127.0.0.1:5173"
    Write-Host "F1 Fantasy Helper is running. Press Ctrl+C to stop."
    while ($true) {
        Start-Sleep -Seconds 1
    }
}
finally {
    Stop-Process -Id $Backend.Id, $Frontend.Id -Force -ErrorAction SilentlyContinue
}
