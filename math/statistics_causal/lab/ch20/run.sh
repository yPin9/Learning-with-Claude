#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
uv run --quiet python ch20/noise.py > "$tmp/noise" & a=$!
uv run --quiet python ch20/weights.py > "$tmp/weights" & b=$!
for s in line plane fwl dummy look; do echo "== $s.py"; uv run --quiet python ch20/$s.py; done
bad=0; wait $a || bad=1; wait $b || bad=1
for s in weights noise; do echo "== $s.py"; cat "$tmp/$s"; done
echo "== plane.py --wrong（忘記常數欄，應該變紅）"
if uv run --quiet python ch20/plane.py --wrong | tail -4; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
