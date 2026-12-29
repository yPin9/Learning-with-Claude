#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
P="uv run --quiet --locked python"
echo "== 什麼都不改會怎樣"
$P practice-d/schedule.py
echo "== 三種方向的日期"
for f in keep buyout chain; do echo "-- $f"; $P practice-d/schedule.py "practice-d/solution/$f.md"; done
echo "== 三種方向都要能通過"
$P practice-d/check.py practice-d/solution/{keep,buyout,chain}.md
echo "== 故意做錯的、空白模板、不存在的檔案、沒給檔案都要失敗"
for f in broken/plan starter/plan nothing; do
  if $P practice-d/check.py "practice-d/$f.md"; then echo "檢查沒有牙齒：$f 也通過了"; exit 1; fi
done
if $P practice-d/check.py > /dev/null 2>&1; then echo "沒給檔案竟然通過"; exit 1; fi
if $P practice-d/schedule.py practice-d/starter/plan.md; then echo "空白模板竟然算得出日期"; exit 1; fi
echo "== 牙齒測試"
$P practice-d/teeth.py
