@echo off
setlocal
cd /d "%~dp0"

REM Create venv if missing
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
)

REM Activate venv (must be CALL)
call ".venv\Scripts\activate"

REM Install deps only if missing
python -c "import streamlit, pandas, numpy" >nul 2>nul
if errorlevel 1 (
  echo Installing missing dependencies...
  python -m pip install -r requirements.txt
)

REM Optional: auto-ingest if DB missing or CSV newer
python -c "import os,sys; csv=r'data\leads.csv'; db=r'rag_demo.sqlite'; need=(not os.path.exists(db)) or (os.path.getmtime(csv) > os.path.getmtime(db)); sys.exit(0 if need else 1)" >nul 2>nul
if not errorlevel 1 (
  echo Ingesting leads...
  python -c "from prepcard.ingest import ingest; ingest(r'data\leads.csv', fresh=True)"
)

REM Run Streamlit in this terminal (same behavior as manual run)
python -m streamlit run PrepCard.py

pause