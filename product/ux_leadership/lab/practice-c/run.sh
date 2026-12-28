#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
py() { uv run --quiet python "$@"; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
node practice-c/scan.mjs > "$T/scan" & A=$!        # 兩支瀏覽器腳本先在背景跑，最後再印
node practice-c/outside.mjs > "$T/outside" & B=$!
echo "== 比對方法自己準不準"; py practice-c/matcher.py
echo "== 參考解答：只看自動比對"; py practice-c/score.py practice-c/solution --auto
echo "== 參考解答：補上 maps_to"; py practice-c/score.py practice-c/solution --hint
py practice-c/check_report.py practice-c/solution
echo "== 故意寫壞的要失敗"
if py practice-c/score.py practice-c/broken --hint; then echo "檢查沒有牙齒：壞的發現表也通過了"; exit 1; fi
if py practice-c/check_report.py practice-c/broken; then echo "檢查沒有牙齒：壞的報告也通過了"; exit 1; fi
echo "== 牙齒測試：參考解答每次只弄壞一處"; py practice-c/teeth.py
wait "$A"; echo "== 機器掃描"; cat "$T/scan"
wait "$B"; echo "== 清單外（劇透）"; cat "$T/outside"
