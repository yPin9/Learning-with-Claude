#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
one() { echo "== $1.py"; uv run --quiet python "ch28/$1.py"; }
(one footprint) > "$tmp/3" & a=$!
(one twostories && one blocks) > "$tmp/1" & b=$!
(one card && one front) > "$tmp/2" & c=$!
bad=0
one graphs || bad=1
echo "== graphs.py --wrong（碰撞點當成普通的中間站，應該變紅）"
if uv run --quiet python ch28/graphs.py --wrong | tail -1; then echo "檢查沒有牙齒"; bad=1; fi
for p in $a $b $c; do wait $p || bad=1; done
cat "$tmp"/1 "$tmp"/2 "$tmp"/3
exit $bad
