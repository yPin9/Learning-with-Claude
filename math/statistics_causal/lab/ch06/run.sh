#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pids=()
for s in coverage two_groups heavy; do uv run --quiet python ch06/$s.py > "$tmp/$s" & pids+=($!); done
for s in dice bell skew fails diagnose; do echo "== $s.py"; uv run --quiet python ch06/$s.py; done
bad=0; for p in "${pids[@]}"; do wait "$p" || bad=1; done
for s in coverage two_groups heavy; do echo "== $s.py"; cat "$tmp/$s"; done
echo "== skew.py --wrong（忘記開根號，應該變紅）"
if uv run --quiet python ch06/skew.py --wrong > "$tmp/wrong"; then echo "檢查沒有牙齒"; exit 1; fi
tail -5 "$tmp/wrong"
exit $bad
