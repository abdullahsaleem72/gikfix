@echo off
title GIKFix - Test Suite Runner
cd /d "%~dp0"

echo =====================================================================
echo    Running GIKFix Automated Test Suite (12 Tests & AI Benchmark)
echo =====================================================================
echo.
python tests\run_all_tests.py
echo.
pause