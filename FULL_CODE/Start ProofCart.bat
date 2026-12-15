@echo off
cd /d "%~dp0.."
if not exist .venv\Scripts\python.exe python -m venv .venv
.venv\Scripts\python.exe -c "import streamlit,rapidfuzz,onnxruntime,tokenizers" 2>nul || .venv\Scripts\python.exe -m pip install -r FULL_CODE\requirements.txt
.venv\Scripts\python.exe FULL_CODE\setup_data.py
if errorlevel 1 goto failed
cd FULL_CODE
..\.venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
if not errorlevel 1 exit /b
:failed
pause
