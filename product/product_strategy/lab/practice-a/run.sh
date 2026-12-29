#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
P="uv run --quiet --locked python"
$P practice-a/facts.py
echo "== 四種選擇都要能通過"
$P practice-a/check.py practice-a/solution/clinic.md practice-a/solution/multi.md practice-a/solution/single.md practice-a/solution/chain.md
echo "== 故意寫壞的要失敗"
if $P practice-a/check.py practice-a/broken/page.md; then echo "檢查沒有牙齒：壞的也通過了"; exit 1; fi
echo "== 空白模板與不存在的檔案也要失敗"
if $P practice-a/check.py practice-a/starter/page.md > /dev/null; then echo "空白模板竟然通過"; exit 1; fi
if $P practice-a/check.py practice-a/nothing.md; then echo "不存在的檔案竟然通過"; exit 1; fi
if $P practice-a/check.py > /dev/null 2>&1; then echo "沒給檔案竟然通過"; exit 1; fi
echo "== 牙齒測試"
$P practice-a/teeth.py
