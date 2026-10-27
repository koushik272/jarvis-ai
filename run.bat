@echo off
title JARVIS - Personal AI Desktop Assistant
cd /d "%~dp0"

echo ========================================================
echo        J.A.R.V.I.S. Desktop Assistant Launching
echo ========================================================
echo.

IF NOT EXIST ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found in .venv!
    echo Please run: python -m venv .venv
    echo and: .venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

echo Activating virtual environment...
call .venv\Scripts\activate.bat

echo Starting JARVIS Desktop Application...
.venv\Scripts\python.exe main.py %*

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Application exited with error code %ERRORLEVEL%.
    pause
)
