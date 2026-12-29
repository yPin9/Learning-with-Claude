#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
P="uv run --quiet --locked python"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
$P practice-c/gen.py "$T"
for f in customers mrr spend survey ai_addon; do cmp "$T/$f.csv" "practice-c/data/$f.csv"; done
echo "資料重新產生後逐位元組相同"
$P practice-c/starter/first.py
$P practice-c/methods.py --menu
echo "== 三種立場都要能通過"
$P practice-c/check.py practice-c/solution/*.md
echo "== 故意寫壞的要失敗"
if $P practice-c/check.py practice-c/broken/audit.md; then echo "檢查沒有牙齒：壞的也通過了"; exit 1; fi
echo "== 空白模板、不存在的檔案、沒給檔案也要失敗"
if $P practice-c/check.py practice-c/starter/audit.md > /dev/null; then echo "空白模板竟然通過"; exit 1; fi
if $P practice-c/check.py practice-c/nothing.md; then echo "不存在的檔案竟然通過"; exit 1; fi
if $P practice-c/check.py > /dev/null 2>&1; then echo "沒給檔案竟然通過"; exit 1; fi
echo "== 牙齒測試"
$P practice-c/teeth.py
echo "== 拆開看"
$P practice-c/solution/audit.py
