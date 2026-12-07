#!/usr/bin/env bash
# Build the offline wheel cache for Linux: vendor/wheels/linux
# Run once while this machine has internet; after that bootstrap.sh is offline.
#
#   ./tools/subtitles/make-wheels.sh
set -euo pipefail
cd "$(dirname "$0")"
HERE=$PWD
ROOT=$(cd ../.. && pwd)
DEST="$ROOT/vendor/wheels/linux"
mkdir -p "$DEST"

PY="$HERE/venv/bin/python"
if [[ ! -x "$PY" ]] || ! "$PY" -m pip --version >/dev/null 2>&1; then
  PY=python3
fi
echo "python: $PY"
echo "dest  : $DEST"
echo

"$PY" -m pip download --only-binary=:all: --dest "$DEST" -r requirements.txt

echo
ls -lh "$DEST"/*.whl | awk '{printf "%8s  %s\n", $5, $9}'
echo "total: $(du -sh "$DEST" | cut -f1)"

# keep vendor/manifest.sha256 in sync (the Windows lines are preserved)
MANIFEST="$ROOT/vendor/manifest.sha256"
tmp=$(mktemp)
[[ -f "$MANIFEST" ]] && grep -v 'vendor/wheels/linux/' "$MANIFEST" > "$tmp" || true
(cd "$ROOT" && sha256sum vendor/wheels/linux/*.whl) >> "$tmp"
sort -k2 -o "$MANIFEST" "$tmp"
rm -f "$tmp"
echo "manifest: $MANIFEST  ($(ls "$DEST"/*.whl | wc -l) linux wheels)"

echo "now run: ./tools/subtitles/bootstrap.sh"
