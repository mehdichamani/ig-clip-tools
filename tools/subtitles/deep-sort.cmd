@echo off
REM Windows launcher: deep language sort (the whole clip, up to 60 seconds).
REM Always starts from clips\detected\unknown, the leftovers of quick sort.
REM Clips it still cannot decide stay in unknown\ untouched.
REM Usage:
REM   deep-sort.cmd               REM re-check detected\unknown
REM   deep-sort.cmd --dry-run     REM report only, no moves
REM   deep-sort.cmd --source "..\..\clips\detected\unknown"
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
if not exist "%~dp0venv\Scripts\python.exe" (
  echo venv missing - run setup-windows.cmd first
  exit /b 1
)
"%~dp0venv\Scripts\python.exe" "%~dp0sort_by_language.py" --mode deep --device cuda --compute-type float16 %*
