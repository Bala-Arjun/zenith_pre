@echo off
cd /d "%~dp0.."
if not exist .venv\Scripts\python.exe (
 echo Run Start ProofCart once with internet access before the offline check.
 pause
 exit /b 1
)
.venv\Scripts\python.exe -X utf8 FULL_CODE\offline_check.py
if errorlevel 1 echo Offline check failed. See the error above.
pause
