#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python ch11/fishing.py > "$tmp/fishing" & a=$!
for s in grow steps line compare ideas forks rules; do echo "== $s.py"; uv run --quiet python ch11/$s.py; done
bad=0; wait $a || bad=1
echo "== fishing.py"; cat "$tmp/fishing"
echo "== steps.py --wrong（BH 遇到第一個失敗就停，應該變紅）"
if uv run --quiet python ch11/steps.py --wrong; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
