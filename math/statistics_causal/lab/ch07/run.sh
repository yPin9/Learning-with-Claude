#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python ch07/hundred.py > "$tmp/hundred" & a=$!
uv run --quiet python ch07/tdist.py > "$tmp/tdist" & b=$!
for s in sensors picked wilson oneside overlap predict; do echo "== $s.py"; uv run --quiet python ch07/$s.py; done
bad=0; wait $a || bad=1; wait $b || bad=1
for s in hundred tdist; do echo "== $s.py"; cat "$tmp/$s"; done
echo "== wilson.py --wrong（漏掉根號裡的 z²/4，應該變紅）"
if uv run --quiet python ch07/wilson.py --wrong; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
