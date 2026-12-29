#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
for s in two event pretest placebo shapes scale triple; do echo "== $s.py"; uv run --quiet python ch31/$s.py; done
echo "== two.py --wrong（漏掉「哪一群」那一欄，應該變紅）"
if uv run --quiet python ch31/two.py --wrong | tail -2; then echo "檢查沒有牙齒"; exit 1; fi
