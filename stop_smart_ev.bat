@echo off
setlocal enabledelayedexpansion

title Smart EV Battery Intelligence - Shutdown Helper

echo ==============================================================================
echo        STOPPING SMART EV BATTERY INTELLIGENCE SERVICES
echo ==============================================================================
echo.

echo [*] Terminating Vite and Uvicorn / Python processes...

:: Stop Vite / Node process running on port 5173
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":5173" ^| findstr "LISTENING"') do (
    echo [*] Killing process on port 5173 (PID %%a)...
    taskkill /F /PID %%a >nul 2>&1
)

:: Stop Uvicorn process running on port 8000
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000" ^| findstr "LISTENING"') do (
    echo [*] Killing process on port 8000 (PID %%a)...
    taskkill /F /PID %%a >nul 2>&1
)

echo [*] Stopping Docker PostgreSQL container if running...
docker stop smart-ev-postgres >nul 2>&1

echo.
echo ==============================================================================
echo   [OK] All Smart EV Battery Intelligence services have been stopped.
echo ==============================================================================
echo.
pause
