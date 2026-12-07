#!/usr/bin/env bash
# Download every post in an Instagram account's "Saved" collection.
#
# Usage: ./tools/saved-downloader/run.sh <ig_username> [extra gallery-dl options]
# Example: ./tools/saved-downloader/run.sh myusername --post-range 1-2
set -euo pipefail
source "$(dirname "$0")/../../lib/common.sh"

if [[ $# -lt 1 ]]; then
  echo "usage: $0 <ig_username> [gallery-dl options...]" >&2
  exit 1
fi
IG_USER="$1"; shift

[[ -f "$COOKIES_FILE" ]] || { echo "cookies.txt not found at $COOKIES_FILE" >&2; exit 1; }

echo "[$(date)] starting saved-posts download for: $IG_USER" | tee -a "$LOGS_DIR/run.log"
exec "$GALLERY_DL" \
  -C "$COOKIES_FILE" \
  --config "$GALLERY_DL_CONFIG" \
  --download-archive "$ARCHIVE_DB" \
  -d "$DOWNLOADS_DIR" \
  "$@" \
  "https://www.instagram.com/${IG_USER}/saved/"
