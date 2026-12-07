@echo off
REM Windows launcher: sort clips\inbox into clips\detected\<language>\
REM Uses the GPU by default; pass --device cpu to override.
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
if not exist "%~dp0venv\Scripts\python.exe" (
  echo venv missing - run setup-windows.cmd first
  exit /b 1
)
"%~dp0venv\Scripts\python.exe" "%~dp0sort_by_language.py" --device cuda --compute-type float16 %*
