@echo off
setlocal enabledelayedexpansion

title Smart EV Battery Intelligence - System Launcher

echo ==============================================================================
echo        SMART EV BATTERY INTELLIGENCE - FULL SYSTEM LAUNCHER
echo ==============================================================================
echo.

cd /d "%~dp0"

:: -----------------------------------------------------------------------------
:: 1. Database Initialization (Docker PostgreSQL or SQLite fallback)
:: -----------------------------------------------------------------------------
echo [1/4] Checking Database Services...

docker --version >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo       Docker CLI detected. Checking if Docker Daemon and PostgreSQL container are running...
    docker ps -a --format "{{.Names}}" 2>nul | findstr /i "smart-ev-postgres" >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        echo       Found 'smart-ev-postgres' container. Starting container...
        docker start smart-ev-postgres >nul 2>&1
        if %ERRORLEVEL% EQU 0 (
            echo       [OK] PostgreSQL container started on port 5432.
        ) else (
            echo       [NOTICE] Docker daemon is not active.
            echo       Backend will automatically run with persistent local SQLite database.
        )
    ) else (
        echo       [INFO] Attempting to spin up PostgreSQL container on port 5432...
        docker run -d --name smart-ev-postgres -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=smart_ev_battery -p 5432:5432 postgres:15 >nul 2>&1
        if %ERRORLEVEL% EQU 0 (
            echo       [OK] PostgreSQL container created and running.
        ) else (
            echo       [NOTICE] Docker daemon is not active.
            echo       Backend will automatically run with persistent local SQLite database.
        )
    )
) else (
    echo       [NOTICE] Docker not found in PATH.
    echo       Backend will automatically run with persistent local SQLite database.
)

:: -----------------------------------------------------------------------------
:: 2. Launch FastAPI Backend Service
:: -----------------------------------------------------------------------------
echo.
echo [2/4] Starting FastAPI Backend on http://localhost:8000...

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Python virtual environment not found at .venv\Scripts\python.exe!
    echo Please create the virtual environment before launching.
    pause
    exit /b 1
)

start "Smart EV Backend (FastAPI)" cmd /k "cd /d "%~dp0" && .venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload"

:: Brief wait for backend startup
timeout /t 3 /nobreak >nul

:: -----------------------------------------------------------------------------
:: 3. Launch React Dashboard Frontend
:: -----------------------------------------------------------------------------
echo.
echo [3/4] Starting React Frontend Dashboard on http://localhost:5173...

if not exist "frontend\node_modules" (
    echo [INFO] Installing frontend dependencies first...
    cd frontend && call npm install && cd ..
)

start "Smart EV Frontend (Vite)" cmd /k "cd /d "%~dp0frontend" && npm run dev"

:: Brief wait for Vite server readiness
timeout /t 3 /nobreak >nul

:: -----------------------------------------------------------------------------
:: 4. Automatically Open Dashboard in Default Web Browser
:: -----------------------------------------------------------------------------
echo.
echo [4/4] Opening Web Dashboard in Default Browser...
start "" "http://localhost:5173"

echo.
echo ==============================================================================
echo   [SUCCESS] Smart EV Battery Intelligence is now running!
echo.
echo   * Web Dashboard:  http://localhost:5173
echo   * Backend API:    http://localhost:8000
echo   * API Docs:       http://localhost:8000/docs
echo   * Health Check:   http://localhost:8000/api/v1/health
echo.
echo   To stop all running services, run 'stop_smart_ev.bat' or close the windows.
echo ==============================================================================
echo.
pause
