@echo off
REM Windows first-run setup. Fully offline: installs from vendor\wheels\win_amd64
REM and copies the CUDA DLLs that CTranslate2 needs.
REM
REM All logic lives in bootstrap.ps1 - pass its flags through, e.g.
REM   setup-windows.cmd -From D:\usb\ig-vendor
REM   setup-windows.cmd -Force
setlocal
cd /d "%~dp0"

where pwsh >nul 2>nul
if %errorlevel%==0 (
  pwsh -NoProfile -ExecutionPolicy Bypass -File "%~dp0bootstrap.ps1" %*
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0bootstrap.ps1" %*
)
if errorlevel 1 pause
endlocal
