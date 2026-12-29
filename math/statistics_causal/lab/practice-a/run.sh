#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python practice-a/teeth.py > "$tmp/teeth" 2>&1 & a=$!
uv run --quiet python practice-a/check.py practice-a/solution > "$tmp/solution" 2>&1 & b=$!
uv run --quiet python practice-a/check.py practice-a/alternative > "$tmp/alternative" 2>&1 & c=$!
for s in explore lines; do echo "== $s.py"; uv run --quiet python practice-a/$s.py; done
bad=0
wait $b || bad=1; echo "== check.py solution"; cat "$tmp/solution"
wait $c || bad=1; echo "== check.py alternative"; cat "$tmp/alternative"
wait $a || bad=1; echo "== teeth.py"; cat "$tmp/teeth"
echo "== check.py starter（空白模板，應該失敗）"
if uv run --quiet python practice-a/check.py practice-a/starter; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
