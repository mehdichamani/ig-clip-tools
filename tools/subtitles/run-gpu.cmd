@echo off
REM Windows launcher: Persian subtitles on the NVIDIA GPU (CUDA).
REM Tuned for faster-whisper int8 models: compute type must stay int8_float16.
REM Extra arguments are appended, so you can still pass --force / --output-dir / --random.
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
if not exist "%~dp0venv\Scripts\python.exe" (
  echo venv missing - run setup-windows.cmd first
  exit /b 1
)
"%~dp0venv\Scripts\python.exe" "%~dp0make_subs.py" --device cuda --compute-type int8_float16 %*
