@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "work\tmp" mkdir "work\tmp"
set "TEMP=%CD%\work\tmp"
set "TMP=%TEMP%"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONUTF8=1"
".venv\Scripts\python.exe" -B manager.py open
if errorlevel 1 (
  echo Unable to start the publisher. Check http://127.0.0.1:19276/ and the project folder.
  pause
)
