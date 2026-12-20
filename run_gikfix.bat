@echo off
title GIKFix - Smart Campus Maintenance System
cd /d "%~dp0"

echo =====================================================================
echo    GIKFix: AI-Powered Smart Campus Maintenance for GIKI
echo    CS325 Software Engineering Project
echo    Team: Muhammad Sudais Khan, Abdullah Saleem, Ezaan Ul Hassan
echo =====================================================================
echo.

where python >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python was not found in your system PATH!
    echo Please install Python 3.9+ from https://www.python.org/
    echo.
    pause
    exit /b 1
)

echo [1/2] Opening GIKFix in your browser (http://127.0.0.1:8000)...
timeout /t 2 /nobreak >nul
start "" http://127.0.0.1:8000

echo [2/2] Starting GIKFix server...
echo Press Ctrl+C in this window to stop the server.
echo.
python run.py

if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Server encountered an issue.
    pause
)