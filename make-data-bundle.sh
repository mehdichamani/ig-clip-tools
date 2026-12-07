#!/usr/bin/env bash
# Package the large, git-ignored files so they can travel between machines
# without putting them in git.
#
#   ./make-data-bundle.sh                    # models + wheels + secrets + archive
#   ./make-data-bundle.sh --with-clips       # also clips/ (finished + pending)
#   ./make-data-bundle.sh --with-downloads   # also downloads/
#   ./make-data-bundle.sh --out /media/usb   # write the bundle there
#
# Output: <out>/ig-clip-tools-data-<stamp>.tar.zst and a .sha256 next to it.
# Restore on the other machine with ./restore-data-bundle.sh <file>.
#
# The bundle carries the same relative paths as the project, so restoring it
# into a fresh clone fills in exactly what git does not track.
set -euo pipefail
cd "$(dirname "$0")"
ROOT=$PWD

OUT="$ROOT/.."
WITH_CLIPS=0
WITH_DOWNLOADS=0

usage() {
  sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-clips)     WITH_CLIPS=1; shift ;;
    --with-downloads) WITH_DOWNLOADS=1; shift ;;
    --out)            OUT="${2:?--out needs a directory}"; shift 2 ;;
    -h|--help)        usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

paths=(
  tools/subtitles/models
  vendor/wheels
  config/cookies.txt
  config/gallery-dl.json
  config/ig_settings.json
  .env
  data/archive.sqlite3
)
(( WITH_CLIPS ))     && paths+=(clips)
(( WITH_DOWNLOADS )) && paths+=(downloads)

existing=()
for p in "${paths[@]}"; do
  [[ -e "$ROOT/$p" ]] && existing+=("$p")
done
if [[ ${#existing[@]} -eq 0 ]]; then
  echo "nothing to bundle (no models, wheels, config, or data found)" >&2
  exit 1
fi

mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)
stamp=$(date +%Y%m%d-%H%M%S)
name="ig-clip-tools-data-$stamp.tar.zst"
target="$OUT/$name"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

echo "listing files..."
mapfile -d '' files < <(find "${existing[@]}" -type f \
  ! -name '*.part' ! -name '.DS_Store' ! -path '*/__pycache__/*' -print0 | sort -z)
if [[ ${#files[@]} -eq 0 ]]; then
  echo "nothing to bundle (the selected folders are empty)" >&2
  exit 1
fi

echo "checksums..."
(cd "$ROOT" && printf '%s\0' "${files[@]}" | xargs -0 sha256sum) > "$work/SHA256SUMS"

{
  echo "ig-clip-tools data bundle"
  echo "created: $(date -Iseconds)"
  echo "host:    $(hostname)"
  echo "commit:  $(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo '?')"
  echo
  echo "contents (${#files[@]} files):"
  for p in "${existing[@]}"; do echo "  $p"; done
  echo
  echo "restore with: ./restore-data-bundle.sh $name"
} > "$work/BUNDLE-INFO.txt"

echo "packing ${#files[@]} files..."
tar --zstd -cf "$target" -C "$ROOT" "${existing[@]}" \
  -C "$work" SHA256SUMS BUNDLE-INFO.txt

(cd "$OUT" && sha256sum "$name" > "$name.sha256")

echo
echo "bundle: $target"
echo "size:   $(du -h "$target" | cut -f1)"
echo "sha256: $(cut -d' ' -f1 "$OUT/$name.sha256")"
echo
echo "copy both files to the other machine, then run:"
echo "  ./restore-data-bundle.sh $(basename "$target")"
