#!/usr/bin/env bash
# Set up the Linux subtitle environment, fully offline. Idempotent.
#
#   ./tools/subtitles/bootstrap.sh
#   ./tools/subtitles/bootstrap.sh --from /media/usb/ig-vendor
#   ./tools/subtitles/bootstrap.sh --force
#
# Wheels come from vendor/wheels/linux (see make-wheels.sh). There is no CUDA
# here: this machine has no NVIDIA card, so everything runs on CPU int8.
set -euo pipefail
cd "$(dirname "$0")"
HERE=$PWD
ROOT=$(cd ../.. && pwd)
VENV="$HERE/venv"
WHEELS="$ROOT/vendor/wheels/linux"
PY="$VENV/bin/python"

FROM=""
FORCE=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --from) FROM="${2:?--from needs a path}"; shift 2 ;;
    --force) FORCE=1; shift ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

if [[ -n "$FROM" ]]; then
  if [[ -d "$FROM/vendor" ]]; then
    mkdir -p "$ROOT/vendor"
    cp -a "$FROM/vendor/." "$ROOT/vendor/"
    echo "copied $FROM/vendor -> $ROOT/vendor"
  fi
  if [[ -d "$FROM/models" ]]; then
    mkdir -p "$HERE/models"
    cp -a "$FROM/models/." "$HERE/models/"
    echo "copied $FROM/models -> $HERE/models"
  fi
fi

echo
echo "== python environment"
HAS_UV=0
command -v uv >/dev/null && HAS_UV=1

if [[ -x "$PY" ]]; then
  echo "  existing venv: $VENV"
elif (( HAS_UV )); then
  uv venv --python 3.13 "$VENV"
else
  python3 -m venv "$VENV"
  "$PY" -m pip install --upgrade pip
fi

echo
echo "== packages (offline)"
shopt -s nullglob
wheels=("$WHEELS"/*.whl)
if (( ${#wheels[@]} == 0 )); then
  cat >&2 <<EOF
ERROR: no wheels in $WHEELS

  build them once on this machine while it is online:
      ./tools/subtitles/make-wheels.sh
  or copy a prepared vendor folder:
      ./tools/subtitles/bootstrap.sh --from /media/usb/ig-vendor
EOF
  exit 1
fi
echo "  wheels: ${#wheels[@]} files"

if (( HAS_UV )); then
  uv pip install --python "$PY" --no-index --find-links "$WHEELS" -r requirements.txt
else
  pipargs=(install --no-index --find-links "$WHEELS" -r requirements.txt)
  (( FORCE )) && pipargs+=(--force-reinstall)
  "$PY" -m pip "${pipargs[@]}"
fi

echo
echo "== verification"
"$PY" -c "import ctranslate2, faster_whisper, av; print('  ctranslate2', ctranslate2.__version__, '| av', av.__version__)"
if [[ ! -f "models/fa-turbo/model.bin" ]]; then
  echo "ERROR: model missing: tools/subtitles/models/fa-turbo/model.bin" >&2
  echo "       copy it from the other machine, or use --from" >&2
  exit 1
fi
echo "  model: ok"

echo
echo "ready:"
echo "  ./tools/subtitles/sort.sh"
echo "  ./tools/subtitles/run.sh --random 1"
