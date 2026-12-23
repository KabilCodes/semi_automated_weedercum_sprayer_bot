@echo off
title AgriGuardian Demo Launcher
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-demo.ps1" %*
if errorlevel 1 (
    echo.
    echo AgriGuardian Demo launcher encountered an error. Review the message above.
    pause
    exit /b 1
)
if "%~1"=="" (
    echo.
    pause
)
