#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT
ORDER=(fit simulate recover classes); PIDS=()
for f in "${ORDER[@]}"; do uv run --quiet --locked python "ch11/$f.py" > "$D/$f" 2>&1 & PIDS+=($!); done   # 四支互不相干，同時跑
for i in "${!ORDER[@]}"; do
  wait "${PIDS[$i]}" || { cat "$D/${ORDER[$i]}"; exit 1; }
  cat "$D/${ORDER[$i]}"
done
