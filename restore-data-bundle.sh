#!/usr/bin/env bash
# Verify and restore a bundle made by make-data-bundle.sh.
#
#   ./restore-data-bundle.sh ../ig-clip-tools-data-20261207-230000.tar.zst
#   ./restore-data-bundle.sh <file> --dry-run    # list what would be restored
#   ./restore-data-bundle.sh <file> --force      # overwrite files that exist
#
# The outer .sha256 is checked when it sits next to the bundle, then the
# per-file SHA256SUMS inside it. Existing files are kept unless --force.
set -euo pipefail
cd "$(dirname "$0")"
ROOT=$PWD

if [[ ! -d "$ROOT/tools/subtitles" ]]; then
  echo "run this from the project root (tools/subtitles not found)" >&2
  exit 1
fi

if [[ $# -lt 1 ]]; then
  sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//' >&2
  exit 2
fi

bundle=$1
shift
force=0
dry_run=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --force)   force=1; shift ;;
    --dry-run) dry_run=1; shift ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

[[ -f "$bundle" ]] || { echo "bundle not found: $bundle" >&2; exit 1; }
bundle=$(realpath "$bundle")

if ! tar -tf "$bundle" >/dev/null 2>&1; then
  echo "not a valid tar.zst archive: $bundle" >&2
  exit 1
fi

# Refuse archives that try to escape the project directory.
if tar -tf "$bundle" | grep -Eq '(^/|(^|/)\.\.(/|$))'; then
  echo "refusing: bundle contains absolute or parent paths" >&2
  exit 1
fi

echo "== verifying archive"
if [[ -f "$bundle.sha256" ]]; then
  (cd "$(dirname "$bundle")" && sha256sum -c "$(basename "$bundle").sha256")
else
  echo "warning: no .sha256 next to the bundle (only inner checksums will be checked)" >&2
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

echo "== extracting"
tar -xf "$bundle" -C "$work"

echo "== verifying files"
(cd "$work" && sha256sum -c SHA256SUMS)

if (( dry_run )); then
  echo "== would restore"
  (cd "$work" && find . -type f \
    ! -name SHA256SUMS ! -name BUNDLE-INFO.txt -printf '%P\n' | sort)
  exit 0
fi

echo "== restoring into $ROOT"
if command -v rsync >/dev/null; then
  opts=(-a --exclude=SHA256SUMS --exclude=BUNDLE-INFO.txt)
  (( force )) || opts+=(--ignore-existing)
  rsync "${opts[@]}" "$work"/ "$ROOT"/
else
  cp_opts=(-a)
  (( force )) || cp_opts+=(-n)
  (cd "$work" && find . -type f \
    ! -name SHA256SUMS ! -name BUNDLE-INFO.txt -print0 \
    | xargs -0 cp "${cp_opts[@]}" --parents -t "$ROOT")
fi

echo
echo "done. next:"
echo "  ./restore-data-bundle.sh $bundle --dry-run   # to see what was skipped"
echo "  ./setup.sh --all                             # if the venv is not built yet"
