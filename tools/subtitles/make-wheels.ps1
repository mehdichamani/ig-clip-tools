<#
.SYNOPSIS
    Build the offline wheel cache used by bootstrap.ps1 (Windows).

.DESCRIPTION
    Run this ONCE on a machine that has internet. It downloads every wheel
    needed to rebuild tools\subtitles\venv into:

        <repo>\vendor\wheels\win_amd64

    After that, bootstrap.ps1 installs everything with --no-index --find-links,
    so the project keeps working with no network at all.
    The wheels folder is git-ignored; only vendor\manifest.sha256 is tracked.

.PARAMETER Proxy
    Optional HTTP proxy, e.g. -Proxy http://192.168.0.100:10810

.PARAMETER IndexUrl
    Optional package index, e.g. -IndexUrl https://mirror-pypi.runflare.com/simple
    The host is also marked trusted, which some mirrors need.

.EXAMPLE
    cd tools\subtitles
    .\make-wheels.ps1
#>
param([string]$Proxy = '', [string]$IndexUrl = '')

$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$root = (Resolve-Path (Join-Path $here '..\..')).Path
$dest = Join-Path $root 'vendor\wheels\win_amd64'
New-Item -ItemType Directory -Force $dest | Out-Null

$py = Join-Path $here 'venv\Scripts\python.exe'
if (Test-Path $py) {
    $pyExe = $py
    $pyArgs = @()
} else {
    $pyExe = 'py'
    $pyArgs = @('-3.13')
}

# `uv venv` creates an environment without pip
& $pyExe @pyArgs -m pip --version *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Output 'pip missing - bootstrapping it with ensurepip'
    & $pyExe @pyArgs -m ensurepip --upgrade
    if ($LASTEXITCODE -ne 0) { exit 'ERROR: could not install pip' }
}

$pipArgs = @("-m", "pip", "download", '--only-binary=:all:', '--dest', $dest,
    '--timeout', '60', '--retries', '10')
if ($Proxy) { $pipArgs += @("--proxy", $Proxy) }
if ($IndexUrl) {
    $pipArgs += @('--index-url', $IndexUrl, '--trusted-host', ([uri]$IndexUrl).Host)
}
$pipArgs += @("-r", (Join-Path $here 'requirements.txt'))

Write-Output "python : $pyExe $($pyArgs -join ' ')"
Write-Output "dest   : $dest"
Write-Output ''

# The two CUDA wheels are half a gigabyte each. pip runs them through a temp
# folder and aborts with PermissionError when a flaky link forces a resume, so
# they come from fetch_wheel.py: parallel ranges, resumable, hash-checked.
Write-Output 'big CUDA wheels (parallel, resumable)'
$cuda = @(
    (Get-Content (Join-Path $here 'requirements-windows-cuda.txt')) |
        Where-Object { $_ -match '^\s*nvidia-' -and $_ -notmatch '^\s*#' } |
        ForEach-Object { ($_ -split '#')[0].Trim() }
)
$fetchArgs = @((Join-Path $here 'fetch_wheel.py'), '--dest', $dest) + $cuda
if ($Proxy) { $fetchArgs += @('--proxy', $Proxy) }
& $pyExe @pyArgs @fetchArgs
if ($LASTEXITCODE -ne 0) { Write-Output 'CUDA wheel download FAILED'; exit 1 }

Write-Output ''
Write-Output 'python packages (pip)'
& $pyExe @pyArgs @pipArgs
if ($LASTEXITCODE -ne 0) { Write-Output 'pip download FAILED'; exit 1 }

Write-Output ''
Get-ChildItem $dest -Filter *.whl | Sort-Object Length -Descending |
    ForEach-Object { '{0,8:N1} MB  {1}' -f ($_.Length / 1MB), $_.Name }
$sum = (Get-ChildItem $dest -Filter *.whl | Measure-Object Length -Sum).Sum
Write-Output ''
Write-Output ('total: {0:N0} MB in {1}' -f ($sum / 1MB), $dest)

# keep vendor\manifest.sha256 in sync (the other platform's lines are preserved)
$rel = 'vendor/wheels/win_amd64'
$manifest = Join-Path $root 'vendor\manifest.sha256'
$keep = @()
if (Test-Path $manifest) {
    $keep = Get-Content $manifest | Where-Object { $_ -notlike "*  $rel/*" }
}
$mine = Get-ChildItem $dest -Filter *.whl | Sort-Object Name | ForEach-Object {
    (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower() + "  $rel/" + $_.Name
}
($keep + $mine) | Sort-Object | Set-Content $manifest -Encoding ascii
Write-Output "manifest: $manifest  ($($mine.Count) windows wheels)"

Write-Output 'now run: .\bootstrap.ps1'
