@echo off
setlocal
cd /d "%~dp0"

echo === PrepCard runner ===
echo Working dir: %CD%
echo.

REM Require venv
if not exist ".venv\Scripts\python.exe" (
  echo ERROR: .venv not found. Run setup once:
  echo   python -m venv .venv
  echo   .venv\Scripts\activate
  echo   python -m pip install -r requirements.txt
  pause
  exit /b 1
)

call ".venv\Scripts\activate"

REM Verify deps exist (no reinstall)
python -c "import streamlit, pandas, numpy" >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
  echo ERROR: Dependencies missing in venv. Run:
  echo   .venv\Scripts\activate
  echo   python -m pip install -r requirements.txt
  pause
  exit /b 1
)

REM Verify data exists
if not exist "data\leads.csv" (
  echo ERROR: data\leads.csv not found.
  pause
  exit /b 1
)

REM Ingest only if DB missing (fast startup)
if not exist "rag_demo.sqlite" (
  echo DB not found - ingesting leads...
  python -c "from prepcard.ingest import ingest; ingest(r'data\leads.csv', fresh=True)"
  if %ERRORLEVEL% NEQ 0 (
    echo ERROR: ingestion failed.
    pause
    exit /b 1
  )
)

echo Starting Streamlit...
python -m streamlit run PrepCard.py

pause