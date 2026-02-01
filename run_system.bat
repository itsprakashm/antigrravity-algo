@echo off
echo Starting AlgoTrading System...

:: Step 1: Perform Authentication (Standalone)
echo 🔐 Performing Angel One Login...
cd backend 
call venv\Scripts\activate 
python perform_login.py
if %ERRORLEVEL% NEQ 0 (
    echo ❌ Login Failed! System execution halted.
    pause
    exit /b %ERRORLEVEL%
)

echo ✅ Login Successful. 
echo ⏳ Waiting 30 seconds before system start...
timeout /t 30

:: Step 2: Start Backend (which will now find the token)
echo 🚀 Starting Backend...
start "AlgoBackend" cmd /k "python app.py"

:: Step 3: Start Frontend
echo 🖥️ Starting Frontend...
cd ../frontend 
start "AlgoFrontend" npm start

cd ..
echo System launching...
echo Backend API: http://localhost:5000
echo Frontend UI: http://localhost:3000
pause
