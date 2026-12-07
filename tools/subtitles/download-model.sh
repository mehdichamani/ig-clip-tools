#!/usr/bin/env bash
# Download the Persian Whisper model (resumable, with visible progress).
#
#   ./tools/subtitles/download-model.sh
#   ./tools/subtitles/download-model.sh <hf-repo> --dest <dir>
set -euo pipefail
source "$(dirname "$0")/../../lib/common.sh"

VENV="$ROOT/tools/subtitles/venv"
PY="$VENV/bin/python"
[[ -x "$PY" ]] || { echo "subtitles venv missing; run ./setup.sh --all" >&2; exit 1; }

unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY
exec "$PY" "$ROOT/tools/subtitles/fetch_model.py" "$@"
