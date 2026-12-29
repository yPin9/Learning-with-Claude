#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
uv run --quiet python ch21/keep.py > "$tmp/keep" & a=$!
uv run --quiet python ch21/proxy.py > "$tmp/proxy" & b=$!
for s in coupon formula twins vif; do echo "== $s.py"; uv run --quiet python ch21/$s.py; done
bad=0; wait $a || bad=1; wait $b || bad=1
for s in keep proxy; do echo "== $s.py"; cat "$tmp/$s"; done
echo "== formula.py --wrong（δ 那條迴歸忘了放背景欄，應該變紅）"
if uv run --quiet python ch21/formula.py --wrong; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
