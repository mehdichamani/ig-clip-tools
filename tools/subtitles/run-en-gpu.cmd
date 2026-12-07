@echo off
REM Windows launcher: English subtitles with the large-v3-turbo model on the GPU.
REM Output: <clip>.en.srt next to the clip; videos under clips\detected\en are
REM moved to clips\subtitled\en after a successful run.
REM Usage:
REM   run-en-gpu.cmd "..\..\clips\detected\en"
REM   run-en-gpu.cmd "..\..\clips\detected\en" --force
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
if not exist "%~dp0venv\Scripts\python.exe" (
  echo venv missing - run setup-windows.cmd first
  exit /b 1
)
if not exist "%~dp0models\en-turbo\model.bin" (
  echo English model missing at %~dp0models\en-turbo
  exit /b 1
)
"%~dp0venv\Scripts\python.exe" "%~dp0make_subs.py" --device cuda --compute-type int8_float16 --language en --model "%~dp0models\en-turbo" %*
