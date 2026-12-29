#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
one() { echo "== $1.py"; uv run --quiet python "ch30/$1.py"; }
(one boots) > "$tmp/4" & a=$!
(one doubly && one paradox) > "$tmp/3" & b=$!
(one overlap && one balance) > "$tmp/2" & c=$!
one theorem; one twins; one four; one pool
bad=0
for p in $a $b $c; do wait $p || bad=1; done
cat "$tmp"/2 "$tmp"/3 "$tmp"/4
echo "== pool.py --wrong（權重寫反，檢查應該變紅）"
if uv run --quiet python ch30/pool.py --wrong; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
