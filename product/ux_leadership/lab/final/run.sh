#!/usr/bin/env bash
# 一次重現 Final 貼的輸出，約半分鐘。瀏覽器只在關卡那一段用到。
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
py() { uv run --quiet python "$@"; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
echo "== 動手前要算的數字"
py final/facts.py
echo "== 空白起點要失敗"
if py final/check.py final/starter; then echo "檢查沒有牙齒：空白的也通過了"; exit 1; fi
echo "== 參考解答要通過"
py final/check.py final/solution
py final/facts.py load final/solution
echo "== 標案驗收那一天，再跑一次練習 E 的關卡"
node practice-e/build_v2.mjs "$T/v2" >/dev/null
cp -R "$T/v2" "$T/off"; sed -i.bak '/id="addon"/d' "$T/off/upgrade.html"; rm "$T/off/upgrade.html.bak"
if node practice-e/solution/gate.mjs --public "$T/v2" --waivers practice-e/solution/waivers.json --today 2027-03-26; then echo "豁免過期了還放行"; exit 1; fi
echo "-- 加購從方案頁拿下來，不帶豁免"
node practice-e/solution/gate.mjs --public "$T/off" --today 2027-03-26
echo "== 牙齒測試：參考解答每次只弄壞一處"
py final/teeth.py
