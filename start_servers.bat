@echo off
setlocal
set "ROOT=%~dp0"

if not exist "%ROOT%backend\.venv\Scripts\python.exe" (
    echo Backend virtual environment not found.
    echo Create it with: python -m venv "%ROOT%backend\.venv"
    pause
    exit /b 1
)

start "TalentMatch Backend" /D "%ROOT%backend" "%ROOT%backend\.venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
start "TalentMatch Frontend" /D "%ROOT%frontend" cmd /k npm run dev -- --host 127.0.0.1

echo Backend:  http://localhost:8000
echo API docs: http://localhost:8000/docs
echo Frontend: http://localhost:5173
