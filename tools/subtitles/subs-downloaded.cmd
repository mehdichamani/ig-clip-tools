@echo off
REM Start the subtitle job fully detached: it keeps running after this window,
REM the terminal, or the SSH session closes.
REM Watch progress in %TEMP%\subs-downloaded.log and %TEMP%\subs-downloaded.status
setlocal
chcp 65001 >nul
start "" /min pwsh -NoProfile -ExecutionPolicy Bypass -File "%~dp0subs-downloaded.ps1"
echo.
echo   Started (detached). This window can be closed.
echo   Log    : %TEMP%\subs-downloaded.log
echo   Status : %TEMP%\subs-downloaded.status
echo.
timeout /t 6 >nul
endlocal
