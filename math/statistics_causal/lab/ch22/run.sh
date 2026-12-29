#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
uv run --quiet python ch22/letter.py > "$tmp/letter" & a=$!
for s in odds fit read collapse separate calib; do echo "== $s.py"; uv run --quiet python ch22/$s.py; done
bad=0; wait $a || bad=1
echo "== letter.py"; cat "$tmp/letter"
echo "== fit.py --wrong（曲率一律當成 1/4，應該變紅）"
if uv run --quiet python ch22/fit.py --wrong | tail -2; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
