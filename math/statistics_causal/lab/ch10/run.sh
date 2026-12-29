#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python ch10/year.py > "$tmp/year" & a=$!
for s in hills size target curse posthoc guard worth; do echo "== $s.py"; uv run --quiet python ch10/$s.py; done
bad=0; wait $a || bad=1
echo "== year.py"; cat "$tmp/year"
echo "== hills.py --wrong（忘記有兩組，應該變紅）"
if uv run --quiet python ch10/hills.py --wrong; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
