<#
.SYNOPSIS
    Set up (or repair) the Windows subtitle environment, fully offline.

.DESCRIPTION
    Idempotent: run it whenever the venv is missing, broken, or after moving the
    project to another machine. It never touches the network.

    What it does:
      1. optionally copies vendor\ data from another drive (-From)
      2. creates tools\subtitles\venv with Python 3.13 if needed
      3. pip install --no-index --find-links vendor\wheels\win_amd64
         (requirements.txt + requirements-windows-cuda.txt)
      4. copies the CUDA DLLs CTranslate2 needs into site-packages\ctranslate2
      5. verifies: model present, ctranslate2 CUDA device count

.PARAMETER From
    Folder that holds a `vendor` and/or `models` tree to copy in when missing,
    e.g. -From D:\usb\ig-vendor

.PARAMETER Force
    Reinstall all packages even if the venv already has them.

.EXAMPLE
    cd tools\subtitles
    .\bootstrap.ps1

.EXAMPLE
    .\bootstrap.ps1 -From D:\usb\ig-vendor
#>
param([string]$From = '', [switch]$Force)

$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$root = (Resolve-Path (Join-Path $here '..\..')).Path
$venv = Join-Path $here 'venv'
$py = Join-Path $venv 'Scripts\python.exe'
$wheels = Join-Path $root 'vendor\wheels\win_amd64'
$model = Join-Path $here 'models\fa-turbo\model.bin'

function Step($text) { Write-Output ""; Write-Output "== $text" }

# --- 0. copy vendored data in -------------------------------------------------
if ($From) {
    Step "copying vendor data from $From"
    foreach ($pair in @(
            @{ src = (Join-Path $From 'vendor'); dst = (Join-Path $root 'vendor') },
            @{ src = (Join-Path $From 'models'); dst = (Join-Path $here 'models') })) {
        if (Test-Path $pair.src) {
            New-Item -ItemType Directory -Force $pair.dst | Out-Null
            Copy-Item (Join-Path $pair.src '*') $pair.dst -Recurse -Force
            Write-Output "  copied $($pair.src) -> $($pair.dst)"
        }
    }
}

# --- 1. venv ------------------------------------------------------------------
Step 'python environment'
if (-not (Test-Path $py)) {
    $pyLauncher = 'py'
    try { & $pyLauncher -3.13 -c "import sys; print(sys.version)" | Out-Null }
    catch { exit 'ERROR: Python 3.13 64-bit is required (https://www.python.org/downloads/)' }
    Write-Output '  creating venv...'
    & $pyLauncher -3.13 -m venv $venv
    if ($LASTEXITCODE -ne 0) { exit 'ERROR: could not create venv' }
} else {
    Write-Output "  existing venv: $venv"
}

# --- 2. packages, offline -----------------------------------------------------
Step 'packages (offline)'
$whlCount = @(Get-ChildItem $wheels -Filter *.whl -ErrorAction SilentlyContinue).Count
if ($whlCount -eq 0) {
    exit "ERROR: no wheels in $wheels`n       build them once on an online machine: .\make-wheels.ps1`n       or pass -From <folder containing vendor\wheels\win_amd64>"
}
Write-Output "  wheels: $whlCount files"

# `uv venv` creates an environment without pip, so pick whichever installer works.
$uv = Get-Command uv -ErrorAction SilentlyContinue
$hasPip = $false
& $py -m pip --version *> $null
if ($LASTEXITCODE -eq 0) { $hasPip = $true }
if (-not $hasPip -and -not $uv) {
    Write-Output '  no pip and no uv: bootstrapping pip with ensurepip'
    & $py -m ensurepip --upgrade
    if ($LASTEXITCODE -ne 0) { exit 'ERROR: could not install pip (and uv is not on PATH)' }
    $hasPip = $true
}

$reqArgs = @('-r', (Join-Path $here 'requirements.txt'),
    '-r', (Join-Path $here 'requirements-windows-cuda.txt'))
if ($uv) {
    $installArgs = @('pip', 'install', '--python', $py, '--no-index', '--find-links', $wheels) + $reqArgs
    if ($Force) { $installArgs += '--reinstall' }
    & uv @installArgs
} else {
    $installArgs = @('-m', 'pip', 'install', '--no-index', '--find-links', $wheels) + $reqArgs
    if ($Force) { $installArgs += '--force-reinstall' }
    & $py @installArgs
}
if ($LASTEXITCODE -ne 0) { exit 'ERROR: offline install failed' }

# --- 3. CUDA dlls -------------------------------------------------------------
Step 'CUDA dlls for CTranslate2'
$sp = Join-Path $venv 'Lib\site-packages'
$ct2 = Join-Path $sp 'ctranslate2'
$dllMap = @(
    @{ from = 'nvidia\cublas\bin\cublas64_12.dll'; to = 'cublas64_12.dll' },
    @{ from = 'nvidia\cublas\bin\cublasLt64_12.dll'; to = 'cublasLt64_12.dll' },
    @{ from = 'nvidia\cublas\bin\cudart64_12.dll'; to = 'cudart64_12.dll' },
    @{ from = 'nvidia\cudnn\bin\cudnn64_9.dll'; to = 'cudnn64_9.dll' }
)
foreach ($d in $dllMap) {
    $src = Join-Path $sp $d.from
    $dst = Join-Path $ct2 $d.to
    if (-not (Test-Path $src)) { exit "ERROR: missing $src (package not installed?)" }
    if ((Test-Path $dst) -and ((Get-Item $dst).Length -eq (Get-Item $src).Length)) {
        Write-Output "  ok      $($d.to)"
    } else {
        Copy-Item $src $dst -Force
        Write-Output "  copied  $($d.to)"
    }
}

# --- 4. verify ----------------------------------------------------------------
Step 'verification'
if (-not (Test-Path $model)) {
    exit "ERROR: model not found: $model`n       copy tools\subtitles\models\fa-turbo from the other machine, or pass -From"
}
Write-Output '  model: ok'

& $py -c "import ctranslate2, faster_whisper, av; print('  packages: ctranslate2', ctranslate2.__version__, '| av', av.__version__)"
if ($LASTEXITCODE -ne 0) { exit 'ERROR: imports failed' }

$gpu = & $py -c "import ctranslate2; print(ctranslate2.get_cuda_device_count())"
if ($gpu -match '^\s*[1-9]') {
    Write-Output "  CUDA: $gpu device(s) - use run-gpu.cmd"
} else {
    Write-Output '  CUDA: none - GPU is unavailable, run.cmd (CPU) still works'
}

Write-Output ''
Write-Output 'ready. next:'
Write-Output '  run-gpu.cmd "..\..\clips"                 (all clips without subtitles)'
Write-Output '  run-gpu.cmd "..\..\clips\downloaded"      (new downloads only)'
Write-Output '  run-gpu.cmd --random 3'
