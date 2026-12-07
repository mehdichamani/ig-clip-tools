#!/usr/bin/env bash
# Sort clips/inbox into clips/detected/<language>/ (faster-whisper language ID).
#
# Usage:
#   ./tools/subtitles/sort.sh
#   ./tools/subtitles/sort.sh --dry-run
#   ./tools/subtitles/sort.sh --device cuda --compute-type float16
set -euo pipefail
source "$(dirname "$0")/../../lib/common.sh"

VENV="$ROOT/tools/subtitles/venv"
PY="$VENV/bin/python"
[[ -x "$PY" ]] || { echo "subtitles venv missing; run ./setup.sh --all" >&2; exit 1; }

# Model downloads are not needed at runtime; drop any Instagram proxy.
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY

exec "$PY" "$ROOT/tools/subtitles/sort_by_language.py" "$@"
