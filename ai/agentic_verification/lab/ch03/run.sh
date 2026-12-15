#!/usr/bin/env bash
# Ch 3 全部確定性範例。用法：bash ai/agentic_verification/lab/ch03/run.sh
# agent 呼叫不在這裡：它們只跑過一次，輸出凍結在 lab/runs/ch03/（指令見 lab/runs/ch03/commands.sh）。
# 這支腳本只做「從凍結的 JSON 取出程式碼 → 用隱藏預言檢查」，每次結果都一樣。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
RUNS="$AV_ROOT/lab/runs/ch03"
cd "$HERE"

echo '== 1. 語言語意：看起來對、其實不同 =='
echo '$ python semantics.py'
python semantics.py
echo '$ node semantics.mjs'
node semantics.mjs

echo
echo '== 2. 從凍結輸出取出 agent 的程式碼 =='
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
for name in run-1 run-2 run-3 vague-1 vague-2 vague-3; do
  python extract.py "$RUNS/$name.json" "$WORK/$name"
done

echo
echo '== 3. 規格寫清楚的三次（prompt.txt） =='
echo '$ python check_slug.py run-1 run-2 run-3'
python check_slug.py "$WORK/run-1" "$WORK/run-2" "$WORK/run-3"

echo '== 4. 只有一句話的三次（prompt-vague.txt） =='
echo '$ python check_slug.py vague-1 vague-2 vague-3'
python check_slug.py "$WORK/vague-1" "$WORK/vague-2" "$WORK/vague-3"

echo '== 5. 節錄：agent 程式碼裡的關鍵行 =='
cd "$WORK"
echo '$ grep -n "noqa" run-3/slug.py'
grep -n "noqa" run-3/slug.py
echo '$ grep -n -E "max_len (<=|<) 0|re.sub|encode" vague-*/slug.py'
grep -n -E "max_len (<=|<) 0|re.sub|encode" vague-*/slug.py
echo '$ grep -n -A1 -E "def test_(chinese|empty_string|max_len_zero)" vague-3/test_slug.py'
grep -n -A1 -E "def test_(chinese|empty_string|max_len_zero)" vague-3/test_slug.py

echo
echo '== 6. 消音：noqa 把一個真的 lint 錯誤藏起來 =='
echo '$ ruff check --no-cache --select F401 run-3/slug.py'
ruff check --no-cache --select F401 run-3/slug.py || true
echo '$ ruff check --no-cache --select F401 --ignore-noqa --output-format concise run-3/slug.py'
ruff check --no-cache --select F401 --ignore-noqa --output-format concise run-3/slug.py || true
