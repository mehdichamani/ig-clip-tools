#!/usr/bin/env bash
# Move the git-ignored files between machines, with a plain (uncompressed) tar.
#
#   ./move.sh backup                         # models + wheels + data (no secrets/media)
#   ./move.sh backup --with-secrets          # + .env, cookies, ig_settings
#   ./move.sh backup --with-media            # + clips/ and downloads/
#   ./move.sh backup --with-secrets --with-media
#
#   ./move.sh restore ../ig-clip-tools-backup-20261207-231500.tar
#
# The archive keeps the project's relative paths, so restoring into a fresh
# clone puts everything back where it belongs. Venvs are never included.
set -euo pipefail
cd "$(dirname "$0")"
ROOT=$PWD

usage() {
  sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'
}

if [[ $# -lt 1 ]]; then
  usage >&2
  exit 2
fi

action=$1
shift

with_media=0
with_secrets=0
archive=""

add_flag() {
  case "$1" in
    --with-media)   with_media=1 ;;
    --with-secrets) with_secrets=1 ;;
    *) return 1 ;;
  esac
}

if [[ "$action" == "restore" ]]; then
  [[ $# -ge 1 && "$1" != --* ]] || { echo "restore needs an archive path" >&2; exit 2; }
  archive=$1
  shift
fi

for arg in "$@"; do
  add_flag "$arg" || { echo "unknown option: $arg" >&2; usage >&2; exit 2; }
done

case "$action" in
  backup)  ;;
  restore) ;;
  *) echo "unknown action: $action (use backup or restore)" >&2; usage >&2; exit 2 ;;
esac

# ---------------------------------------------------------------- backup ----
if [[ "$action" == "backup" ]]; then
  paths=()
  add_path() {
    if [[ -e "$ROOT/$1" ]]; then paths+=("$1"); fi
    return 0
  }

  # Non-git runtime data: models, offline wheels, the download archive.
  add_path tools/subtitles/models
  add_path vendor/wheels
  add_path data

  if (( with_secrets )); then
    add_path .env
    add_path config/cookies.txt
    add_path config/ig_settings.json
  fi

  if (( with_media )); then
    add_path clips
    add_path downloads
  fi

  if [[ ${#paths[@]} -eq 0 ]]; then
    echo "nothing to back up" >&2
    exit 1
  fi

  stamp=$(date +%Y%m%d-%H%M%S)
  target="$ROOT/../ig-clip-tools-backup-$stamp.tar"
  target=$(realpath -m "$target")

  echo "archive: $target"
  echo "paths:"
  for p in "${paths[@]}"; do echo "  $p"; done

  tar -cf "$target" -C "$ROOT" \
    --exclude='.DS_Store' --exclude='__pycache__' --exclude='*.part' \
    "${paths[@]}"

  echo
  echo "done: $(du -h "$target" | cut -f1)  ($target)"
  exit 0
fi

# --------------------------------------------------------------- restore ----
[[ -f "$archive" ]] || { echo "archive not found: $archive" >&2; exit 1; }
archive=$(realpath "$archive")

if ! tar -tf "$archive" >/dev/null 2>&1; then
  echo "not a valid tar archive: $archive" >&2
  exit 1
fi

if tar -tf "$archive" | grep -Eq '(^/|(^|/)\.\.(/|$))'; then
  echo "refusing: archive contains absolute or parent paths" >&2
  exit 1
fi

if (( with_secrets || with_media )); then
  echo "note: --with-secrets/--with-media only affect backup; restoring the whole archive"
fi

echo "restoring into $ROOT"
tar -xf "$archive" -C "$ROOT"
echo "done."
