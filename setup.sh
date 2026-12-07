#!/usr/bin/env bash
# Create the main virtualenv (gallery-dl) and install deps.
#
#   ./setup.sh              # main env only
#   ./setup.sh --all        # main env + subtitles env (downloads the Persian model)
set -euo pipefail
cd "$(dirname "$0")"

PYVER="${PYVER:-3.13}"

if command -v uv >/dev/null; then
  uv venv --python "$PYVER" .venv
  uv pip install --python .venv/bin/python -r requirements.txt
else
  python3 -m venv .venv
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements.txt
fi

mkdir -p downloads logs data config
.venv/bin/gallery-dl --config config/gallery-dl.json --version >/dev/null

if [[ "${1:-}" == "--all" ]]; then
  ./tools/subtitles/setup.sh
fi

echo
echo "done. next steps:"
echo "  1. put cookies.txt in config/"
echo "  2. ./tools/saved-downloader/run.sh <ig_username>"
echo "  3. ./tools/subtitles/run.sh --random 1   # needs --all"
