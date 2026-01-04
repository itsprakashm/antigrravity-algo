@echo off
title AlgoProd System Launcher
color 0A

echo ===================================================
echo    AlgoProd Trading System - One Click Launcher
echo ===================================================
echo.

:: 1. Check Python
py --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH - tested py launcher.
    pause
    exit
)

:: 2. Check Node
npm --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Node.js is not installed or not in PATH.
    pause
    exit
)

echo [INFO] Starting Backend Server...
start "AlgoProd Backend" cmd /k "cd backend && if not exist venv (py -m venv venv && call venv\Scripts\activate && pip install -r requirements.txt) else (call venv\Scripts\activate) && py app.py"

echo [INFO] Starting Frontend Dashboard...
timeout /t 5
start "AlgoProd Dashboard" cmd /k "cd frontend && if not exist node_modules (npm install) && npm start"

echo.
echo [SUCCESS] System is starting up!
echo - Backend: http://localhost:5000
echo - Frontend: http://localhost:3000
echo.
pause
