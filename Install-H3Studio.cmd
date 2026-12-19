@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3.11 "%~dp0setup_windows.py"
) else (
    python "%~dp0setup_windows.py"
)
if errorlevel 1 (
    echo.
    echo Setup did not complete. Review the message above.
    echo Requires Windows and Python 3.11 from https://www.python.org/downloads/
    pause
    exit /b 1
)
