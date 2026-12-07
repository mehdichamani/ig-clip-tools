#!/usr/bin/env bash
# Build a self-contained, offline Windows transfer folder.
#
#   ./make-bundle.sh [output-dir]
#
# Contains: the tracked project, the Persian model, the Windows wheels, and
# checksums. No Linux .venv, no downloads/ or logs/.
set -euo pipefail
cd "$(dirname "$0")"

OUT="${1:-$PWD/../ig-clip-tools-portable}"
echo "bundle -> $OUT"

if [[ -e "$OUT" ]]; then
  echo "output already exists, remove it first: $OUT" >&2
  exit 1
fi

mkdir -p "$OUT"
git archive HEAD | tar -x -C "$OUT"

mkdir -p "$OUT/tools/subtitles/models" "$OUT/vendor"
cp -a tools/subtitles/models/fa-turbo "$OUT/tools/subtitles/models/"
# Language-ID model for the inbox sorter (skipped when it was never downloaded).
[[ -d tools/subtitles/models/base-lid ]] && \
  cp -a tools/subtitles/models/base-lid "$OUT/tools/subtitles/models/"
# English transcription model (large-v3-turbo CT2).
[[ -d tools/subtitles/models/en-turbo ]] && \
  cp -a tools/subtitles/models/en-turbo "$OUT/tools/subtitles/models/"
cp -a vendor/wheels "$OUT/vendor/wheels"
[[ -f vendor/manifest.sha256 ]] && cp vendor/manifest.sha256 "$OUT/vendor/"

echo "writing checksums..."
(cd "$OUT" && find tools/subtitles/models vendor -type f -print0 \
  | sort -z | xargs -0 sha256sum > SHA256SUMS)

echo
echo "files:"
du -sh "$OUT" "$OUT/tools/subtitles/models" "$OUT/vendor/wheels"
echo
echo "copy this folder to the Windows machine and follow README-WINDOWS.md:"
echo "  $OUT"
