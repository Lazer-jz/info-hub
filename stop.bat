@echo off
title Stop ONEPIECE Info Hub
echo Stopping server on port 18760...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":18760" ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>nul
    echo Stopped PID %%a
)
echo Done.
pause
