@echo off
title JARVIS - Localhost Assistant Controller (Port 3000)
cd /d "%~dp0"

echo ========================================================
echo   J.A.R.V.I.S. Localhost Controller Launching
echo   Access in browser: http://localhost:3000
echo   Microphone Voice Control + Local Browser Automation
echo ========================================================
echo.

IF NOT EXIST ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found in .venv!
    pause
    exit /b 1
)

echo Starting JARVIS Localhost Server on Port 3000...
echo Opening http://localhost:3000 in your browser...
.venv\Scripts\python.exe main.py --web --port 3000
pause
