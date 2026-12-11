@echo off
setlocal
set "ROOT=%~dp0"
cd "%ROOT%"
call "%ROOT%.venv\Scripts\activate"
start /B "%ROOT%.venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
timeout /t 2 /nobreak > nul
echo Backend starting on http://localhost:8000