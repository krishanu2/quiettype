@echo off
cd /d "%~dp0"
py -3.13 -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" install_models.py
if errorlevel 1 goto failed
".venv\Scripts\python.exe" install_indic.py
if errorlevel 1 goto failed
echo Setup complete. Open Start QuietType.cmd.
pause
exit /b 0
:failed
echo Setup failed. Check Python 3.13 x64 and network access.
pause
exit /b 1
