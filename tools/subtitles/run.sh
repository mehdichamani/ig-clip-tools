#!/usr/bin/env bash
# Persian subtitles for clips (faster-whisper, CPU int8).
#
# Usage:
#   ./tools/subtitles/run.sh clips/detected/fa
#   ./tools/subtitles/run.sh --random            # one random clip
#   ./tools/subtitles/run.sh --random 3 --model /path/to/model
set -euo pipefail
source "$(dirname "$0")/../../lib/common.sh"

VENV="$ROOT/tools/subtitles/venv"
PY="$VENV/bin/python"
[[ -x "$PY" ]] || { echo "subtitles venv missing; run ./setup.sh --all" >&2; exit 1; }

# Models come straight from HuggingFace; the Instagram proxy (exported by
# lib/common.sh) is not needed and may not be running.
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY

exec "$PY" "$ROOT/tools/subtitles/make_subs.py" "$@"
