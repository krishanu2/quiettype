@echo off
cd /d "%~dp0"
python quiettype.py
if errorlevel 1 pause
