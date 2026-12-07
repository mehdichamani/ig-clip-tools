#!/usr/bin/env bash
# Full saved-posts archive with retries; run inside tmux.
# Usage: ./tools/saved-downloader/run-full.sh <ig_username>
set -uo pipefail
source "$(dirname "$0")/../../lib/common.sh"

if [[ $# -lt 1 ]]; then
  echo "usage: $0 <ig_username>" >&2
  exit 1
fi
IG_USER="$1"
LOG="$LOGS_DIR/full.log"

for i in $(seq 1 20); do
  if "$(dirname "$0")/run.sh" "$IG_USER" >>"$LOG" 2>&1; then
    echo "[$(date -Is)] finished successfully" >>"$LOG"
    exit 0
  fi
  echo "[$(date -Is)] failed (attempt $i), retrying in 5min" >>"$LOG"
  sleep 300
done

echo "[$(date -Is)] gave up after 20 attempts" >>"$LOG"
exit 1
