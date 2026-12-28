@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto failed
)
if not exist ".venv\codemind.ready" (
  .venv\Scripts\python.exe -m pip install -r requirements.txt
  if errorlevel 1 goto failed
  echo ready>.venv\codemind.ready
)
echo Open http://127.0.0.1:8000 when the server is ready.
.venv\Scripts\python.exe run.py
if errorlevel 1 goto failed
exit /b
:failed
echo CodeMind could not start. Check the preceding error and install Python 3.12 x64 with the Python launcher.
pause
exit /b 1
