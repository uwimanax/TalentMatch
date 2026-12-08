@echo off
setlocal
pushd "%~dp0backend"

if not exist ".venv\Scripts\python.exe" (
    echo Backend virtual environment not found.
    echo Create it with: python -m venv .venv
    pause
    popd
    exit /b 1
)

".venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
set "EXIT_CODE=%ERRORLEVEL%"
popd
pause
exit /b %EXIT_CODE%
