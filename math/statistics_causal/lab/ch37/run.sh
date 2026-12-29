#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
one() { echo "== $1.py"; uv run --quiet python "ch37/$1.py"; }
(one evalue && one negative) > "$tmp/2" & a=$!
(one bench && one bounds) > "$tmp/1" & b=$!
bad=0
one flip; one need || bad=1
echo "== need.py --wrong（公式漏掉分母，應該變紅）"
if uv run --quiet python ch37/need.py --wrong | tail -1; then echo "檢查沒有牙齒"; bad=1; fi
for p in $a $b; do wait $p || bad=1; done
cat "$tmp"/1 "$tmp"/2
exit $bad
