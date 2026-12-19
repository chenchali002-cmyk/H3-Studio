@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run Install-H3Studio.cmd first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" setup_windows.py --start
if errorlevel 1 (
    pause
    exit /b 1
)
