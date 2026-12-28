#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
py() { uv run --quiet python "$@"; }
echo "== 動手前要算的數字"
py practice-d/whatif.py goal
py practice-d/whatif.py proxy
py practice-d/whatif.py tickets
echo "== 空白模板有多少待辦"
py practice-d/check.py practice-d/starter || true
echo "== 參考解答要通過"
py practice-d/check.py practice-d/solution
py practice-d/whatif.py map practice-d/solution
py practice-d/whatif.py bl10 practice-d/solution
echo "== 另一份排序不同的解答也要通過"
py practice-d/check.py practice-d/alternative
py practice-d/whatif.py map practice-d/alternative
echo "== 故意寫壞的要失敗"
if py practice-d/check.py practice-d/broken; then echo "檢查沒有牙齒：壞的也通過了"; exit 1; fi
echo "== 牙齒測試：參考解答每次只弄壞一處"
py practice-d/teeth.py
