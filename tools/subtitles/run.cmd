@echo off
REM Windows launcher for the Persian subtitle tool.
REM First run: setup-windows.cmd   (installs from .\wheels, no internet needed)
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
if not exist "%~dp0venv\Scripts\python.exe" (
  echo venv missing - run setup-windows.cmd first
  exit /b 1
)
REM No cd: relative clip paths stay relative to the current directory.
"%~dp0venv\Scripts\python.exe" "%~dp0make_subs.py" %*
