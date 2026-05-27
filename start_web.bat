@echo off
echo ===================================================
echo   COMVIS BOX AI - WEB DASHBOARD
echo ===================================================

echo [1] Cai dat thu vien moi (fastapi, uvicorn)...
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

echo [2] Khoi dong Web Server...
.\.venv\Scripts\python.exe -m uvicorn src.web.app:app --reload --host 127.0.0.1 --port 8000

pause
