@echo off
echo Starting AlgoTrading System...

:: Start Backend
start "AlgoBackend" cmd /k "cd backend && call venv\Scripts\activate && py app.py || py app.py"

:: Start Frontend
start "AlgoFrontend" cmd /k "cd frontend && npm start"

echo System launching in separate windows.
echo Please check both windows for logs.
echo Backend API: http://localhost:5000
echo Frontend UI: http://localhost:3000
pause
