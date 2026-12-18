@echo off
cd /d "%~dp0.."
if not exist .venv\Scripts\python.exe python -m venv .venv
.venv\Scripts\python.exe -c "import streamlit,rapidfuzz,onnxruntime,tokenizers; import sys; sys.exit(tokenizers.__version__ != '0.23.3')" 2>nul || .venv\Scripts\python.exe -m pip install -r FULL_CODE\requirements.txt
if errorlevel 1 goto failed
.venv\Scripts\python.exe FULL_CODE\setup_data.py
if errorlevel 1 goto failed
cd FULL_CODE
..\.venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
if not errorlevel 1 exit /b
:failed
pause
