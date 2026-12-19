@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -X utf8 scripts\poster_desk.py --open
) else (
    python -X utf8 scripts\poster_desk.py --open
)
if errorlevel 1 pause
