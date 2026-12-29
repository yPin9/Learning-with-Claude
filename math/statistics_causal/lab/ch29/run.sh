#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
one() { echo "== $1.py"; uv run --quiet python "ch29/$1.py"; }
(one amplify) > "$tmp/3" & a=$!
(one one && one subset && one roles) > "$tmp/1" & b=$!
(one six && one direct && one mbias) > "$tmp/2" & c=$!
bad=0
one formula || bad=1
echo "== formula.py --wrong（漏掉「X 直接影響 Z」那一項，應該變紅）"
if uv run --quiet python ch29/formula.py --wrong | tail -1; then echo "檢查沒有牙齒"; bad=1; fi
for p in $a $b $c; do wait $p || bad=1; done
cat "$tmp"/1 "$tmp"/2 "$tmp"/3
exit $bad
