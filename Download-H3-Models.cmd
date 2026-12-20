@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run Install-H3Studio.cmd first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -B model_store.py --pack h3 %*
set "rc=%errorlevel%"
if "%~1"=="" pause
exit /b %rc%
