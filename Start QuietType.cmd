@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" quiettype.py
) else (
  python quiettype.py
)
if errorlevel 1 pause
