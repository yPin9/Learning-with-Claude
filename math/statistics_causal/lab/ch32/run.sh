#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
for s in toy bacon cells csdid event seeds choose; do echo "== $s.py"; uv run --quiet python ch32/$s.py; done
bad=0
echo "== bacon.py --wrong（權重忘了乘上處理的變異，應該變紅）"
if uv run --quiet python ch32/bacon.py --wrong | tail -1; then echo "檢查沒有牙齒"; bad=1; fi
echo "== csdid.py --wrong（把已經上線的也拿來當對照，應該變紅）"
if uv run --quiet python ch32/csdid.py --wrong; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad
