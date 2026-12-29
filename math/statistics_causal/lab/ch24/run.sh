#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python ch24/ahead.py > "$tmp/ahead" & a=$!
uv run --quiet python ch24/backtest.py > "$tmp/backtest" & b=$!
bad=0
for s in split walks lag cosine; do echo "== $s.py"; uv run --quiet python ch24/$s.py; done
wait $a || bad=1; echo "== ahead.py"; cat "$tmp/ahead"
wait $b || bad=1; echo "== backtest.py"; cat "$tmp/backtest"
echo "== lag.py --wrong（交叉項少算一半，核對應該變紅）"
if uv run --quiet python ch24/lag.py --wrong | grep "核對"; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
