#!/usr/bin/env bash
# Create the isolated subtitle environment and fetch the Persian model.
#
# Much lighter than the old WhisperX setup: no torch, no separate alignment model.
# faster-whisper ships CTranslate2 (int8) and runs fine on CPU.
set -euo pipefail
cd "$(dirname "$0")"

VENV=venv
PY="$VENV/bin/python"

if command -v uv >/dev/null; then
  uv venv --python 3.13 "$VENV"
  uv pip install --python "$PY" -r requirements.txt
else
  python3 -m venv "$VENV"
  "$PY" -m pip install --upgrade pip
  "$PY" -m pip install -r requirements.txt
fi

"$PY" -c "import faster_whisper, ctranslate2; print('faster-whisper ok, ctranslate2', ctranslate2.__version__)"

./download-model.sh

echo
echo "subtitles env ready. try:"
echo "  ./tools/subtitles/sort.sh            # needs models/base-lid"
echo "  ./tools/subtitles/run.sh --random 1"
