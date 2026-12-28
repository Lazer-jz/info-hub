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

"%PY%" -c "import fastapi, uvicorn, feedparser, trafilatura, jieba, httpx, apscheduler, dotenv, rank_bm25, rapidfuzz, ddgs, bilibili_api, akshare" >nul 2>nul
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

start "" /min "%PY%" -c "import time,os,subprocess; time.sleep(2); url='http://127.0.0.1:18760'; paths=[os.path.join(os.environ.get('ProgramFiles(x86)',''),'Microsoft','Edge','Application','msedge.exe'),os.path.join(os.environ.get('ProgramFiles',''),'Microsoft','Edge','Application','msedge.exe'),os.path.join(os.environ.get('LocalAppData',''),'Microsoft','Edge','Application','msedge.exe')]; edge=next((p for p in paths if p and os.path.isfile(p)),None); subprocess.Popen([edge,'--new-window',url]) if edge else os.startfile(url)"
echo Server starting at http://127.0.0.1:18760
echo Edge will open automatically. Close this window to stop.
echo.

"%PY%" -m uvicorn backend.main:app --host 127.0.0.1 --port 18760

echo.
echo Server stopped.
pause
