@echo off
title Marks Register - Live
cd /d "%~dp0"

echo ==========================================
echo   Marks Register - Live (starting...)
echo ==========================================

where python >nul 2>nul
if errorlevel 1 (
    echo Python is not installed.
    echo Install it first from https://www.python.org/downloads/
    echo IMPORTANT: tick "Add Python to PATH" during install.
    pause
    exit /b 1
)

python -c "import aiohttp" >nul 2>nul
if errorlevel 1 (
    echo Installing required package aiohttp ...
    pip install -r requirements.txt
)

echo.
echo Starting... keep this window open.
echo Then open  http://localhost:8480  in your browser.
echo Other computers on your network can open
echo   http://YOUR-PC-NAME-OR-IP:8480
echo.
python app.py
pause
