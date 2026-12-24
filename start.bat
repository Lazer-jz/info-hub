@echo off
title ONEPIECE Info Hub
cd /d "%~dp0"

set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=C:\Python314\python.exe"
if not exist "%PY%" set "PY=python"

echo ============================================
echo   ONEPIECE Info Hub - Starting
echo ============================================
echo Python: %PY%
echo.

"%PY%" -c "import fastapi, uvicorn, feedparser, trafilatura, jieba, httpx, apscheduler, dotenv, rank_bm25, rapidfuzz, ddgs" >nul 2>nul
if errorlevel 1 (
    echo Installing dependencies, please wait...
    "%PY%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Dependency install failed. Run manually:
        echo   "%PY%" -m pip install -r requirements.txt
        pause
        exit /b 1
    )
)

start "" /min "%PY%" -c "import time,webbrowser; time.sleep(2); webbrowser.open('http://127.0.0.1:18760')"
echo Server starting at http://127.0.0.1:18760
echo Browser will open automatically. Close this window to stop.
echo.

"%PY%" -m uvicorn backend.main:app --host 127.0.0.1 --port 18760

echo.
echo Server stopped.
pause
