#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
P="uv run --quiet --locked python"
echo "== 先算再寫"
$P final/facts.py budget jia bid
$P final/facts.py names 甲
echo "== 兩份方向相反的示範"
$P final/facts.py plan final/solution/chain final/solution/clinic
echo "== 兩份示範，加上通過檢查的爛策略"
$P final/check.py final/solution/chain final/solution/clinic final/hollow
echo "== 空白模板、不存在的資料夾、沒給參數都要失敗"
OUT=$($P final/check.py final/starter final/nothing || true)
echo "$OUT"
if [ "$(grep -c '：FAIL' <<< "$OUT")" -ne 2 ]; then echo "檢查沒有牙齒：有一份不該通過的通過了"; exit 1; fi
if $P final/check.py > /dev/null 2>&1; then echo "沒給資料夾竟然通過"; exit 1; fi
if $P final/facts.py plan final/starter; then echo "空白模板竟然算得出現金"; exit 1; fi
echo "== 牙齒測試"
$P final/teeth.py
