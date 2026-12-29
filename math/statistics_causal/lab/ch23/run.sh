#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
uv run --quiet python ch23/few.py > "$tmp/few" & a=$!
uv run --quiet python ch23/fake.py > "$tmp/fake" & b=$!
for s in deff people sandwich over; do echo "== $s.py"; uv run --quiet python ch23/$s.py; done
bad=0; wait $a || bad=1; wait $b || bad=1
for s in fake few; do echo "== $s.py"; cat "$tmp/$s"; done
echo "== sandwich.py --wrong（忘了先在群裡加總，應該變紅）"
if uv run --quiet python ch23/sandwich.py --wrong | tail -3; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
