#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 參考解答要通過"
uv run --quiet python practice-a/check.py practice-a/solution
echo "== 故意寫壞的要失敗"
if uv run --quiet python practice-a/check.py practice-a/broken; then echo "檢查沒有牙齒：壞的也通過了"; exit 1; fi
echo "== 牙齒測試：參考解答每次只弄壞一處"
uv run --quiet python practice-a/teeth.py
