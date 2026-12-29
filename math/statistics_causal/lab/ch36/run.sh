#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
some() { for s in "$@"; do echo "== $s.py"; uv run --quiet python ch36/$s.py; done; }
some shapes > "$tmp/a" & a=$!
some blind length > "$tmp/b" & b=$!
bad=0
some jump hits control
wait $b || bad=1; cat "$tmp/b"
wait $a || bad=1; cat "$tmp/a"
echo "== jump.py --wrong（斜率從第 0 週起算，核對應該變紅）"
out=$(uv run --quiet python ch36/jump.py --wrong | grep -E "核對|把記憶"); echo "$out"
if grep -q "一致" <<< "$out"; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
