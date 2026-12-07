#!/usr/bin/env bash
# Deep language sort: gives the model the whole clip (up to 60 seconds).
# Always starts from clips/detected/unknown (the leftovers of quick sort);
# clips it still cannot decide stay in unknown/ untouched.
#
# Usage:
#   ./tools/subtitles/deep-sort.sh
#   ./tools/subtitles/deep-sort.sh --dry-run
#   ./tools/subtitles/deep-sort.sh --source clips/detected/unknown
set -euo pipefail
source "$(dirname "$0")/../../lib/common.sh"

VENV="$ROOT/tools/subtitles/venv"
PY="$VENV/bin/python"
[[ -x "$PY" ]] || { echo "subtitles venv missing; run ./setup.sh --all" >&2; exit 1; }

# Model downloads are not needed at runtime; drop any Instagram proxy.
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY

exec "$PY" "$ROOT/tools/subtitles/sort_by_language.py" --mode deep "$@"
