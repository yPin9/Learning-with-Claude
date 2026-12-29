#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pids=()
for s in kinds fails apply; do uv run --quiet python ch08/$s.py > "$tmp/$s" & pids+=($!); done
for s in five mirror unit reps shuffle; do echo "== $s.py"; uv run --quiet python ch08/$s.py; done
bad=0; for p in "${pids[@]}"; do wait "$p" || bad=1; done
for s in kinds fails apply; do echo "== $s.py"; cat "$tmp/$s"; done
echo "== mirror.py --wrong（抽完不放回去，應該變紅）"
if uv run --quiet python ch08/mirror.py --wrong; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
