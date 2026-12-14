@echo off
setlocal
set "DB=%~dp0backend\data\verify-season-0010.db"
if not exist "%DB%" (
    echo Full-season database not found at "%DB%". No fallback to the main database.
    pause
    exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" -DatabasePath "%DB%"
if errorlevel 1 pause
