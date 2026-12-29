#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python ch04/swap.py > "$tmp/swap" & a=$!
uv run --quiet python ch04/power.py > "$tmp/power" & b=$!
for s in shape counts product cost cap whale; do echo "== $s.py"; uv run --quiet python ch04/$s.py; done
bad=0; wait $a || bad=1; wait $b || bad=1
for s in power swap; do echo "== $s.py"; cat "$tmp/$s"; done
for s in counts cost; do
  echo "== $s.py --wrong（應該變紅）"
  if uv run --quiet python ch04/$s.py --wrong; then echo "檢查沒有牙齒"; bad=1; fi
done
exit $bad
