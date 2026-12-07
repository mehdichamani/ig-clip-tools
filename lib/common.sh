#!/usr/bin/env bash
# Shared paths/settings for every tool in this repo.
# Usage (from a tool script): source "$(dirname "$0")/../../lib/common.sh"

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export ROOT

export PY="$ROOT/.venv/bin/python"
export GALLERY_DL="$ROOT/.venv/bin/gallery-dl"

export CONFIG_DIR="$ROOT/config"
export DATA_DIR="$ROOT/data"
export DOWNLOADS_DIR="$ROOT/downloads"
export LOGS_DIR="$ROOT/logs"

# Secrets (never commit; see .gitignore)
export COOKIES_FILE="$CONFIG_DIR/cookies.txt"

export GALLERY_DL_CONFIG="$CONFIG_DIR/gallery-dl.json"
export ARCHIVE_DB="$DATA_DIR/archive.sqlite3"

# Override with: IG_PROXY=http://127.0.0.1:10808 ./tools/.../run.sh
export IG_PROXY="${IG_PROXY:-http://127.0.0.1:10808}"
export http_proxy="$IG_PROXY"
export https_proxy="$IG_PROXY"

mkdir -p "$DOWNLOADS_DIR" "$LOGS_DIR" "$DATA_DIR"
