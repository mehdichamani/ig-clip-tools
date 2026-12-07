# Worker: sorts clips\inbox by language, then builds subtitles for the Persian
# clips. Launched detached by subs-downloaded.cmd, so closing the terminal or
# dropping the SSH connection does not stop it.
$ErrorActionPreference = 'Stop'
$tool   = $PSScriptRoot
$log    = Join-Path $env:TEMP 'subs-downloaded.log'
$status = Join-Path $env:TEMP 'subs-downloaded.status'

$env:PYTHONUNBUFFERED = '1'   # stream every clip line into the log immediately
$env:PYTHONUTF8 = '1'
Set-Location $tool

# A second writer on the same files would corrupt them: clear leftovers first.
Get-CimInstance Win32_Process |
    Where-Object {
        ($_.CommandLine -like '*make_subs*' -or $_.CommandLine -like '*sort_by_language*') -and
        $_.ProcessId -ne $PID
    } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

$started = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')
"started=$started`npid=$PID`nstate=running`nlog=$log" | Set-Content $status -Encoding utf8

# Stage 1: inbox -> detected/<lang>/  (skips clips already sorted).
& cmd.exe /c "sort.cmd 1>> `"$log`" 2>&1"
$sortCode = $LASTEXITCODE

# Stage 2: Persian subtitles only, then detected/fa -> subtitled/fa.
& cmd.exe /c "run-gpu.cmd `"..\..\clips\detected\fa`" --language fa 1>> `"$log`" 2>&1"
$code = $LASTEXITCODE
if ($sortCode -ne 0 -and $code -eq 0) { $code = $sortCode }

$finished = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')
"started=$started`npid=$PID`nstate=finished`nexit=$code`nfinished=$finished`nlog=$log" |
    Set-Content $status -Encoding utf8
