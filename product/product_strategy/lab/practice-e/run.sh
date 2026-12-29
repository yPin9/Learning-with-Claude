#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
P="uv run --quiet --locked python"
$P practice-e/starter/first.py
$P practice-e/facts.py --menu
echo "== 三個方向都要能通過"
$P practice-e/check.py practice-e/solution/*.md
echo "== 故意寫壞的、空白模板、不存在的檔案，三份都要失敗"
OUT=$($P practice-e/check.py practice-e/broken/plan.md practice-e/starter/plan.md practice-e/nothing.md || true)
echo "$OUT"
if [ "$(grep -c '：FAIL' <<< "$OUT")" -ne 3 ]; then echo "檢查沒有牙齒：有一份不該通過的通過了"; exit 1; fi
if $P practice-e/check.py > /dev/null 2>&1; then echo "沒給檔案竟然通過"; exit 1; fi
echo "== 牙齒測試"
$P practice-e/teeth.py
echo "== 示範解答的計算"
$P practice-e/solution/count.py
$P practice-e/facts.py --refund 2027-03 2027-08
