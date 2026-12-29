#!/usr/bin/env bash
# 練習 D：重算數字、停損的誤停與漏停、檢查四份資料夾、再檢查檢查器自己
cd "$(dirname "$0")/.."
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
py() { uv run --quiet python "$@"; }
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
py practice-d/measure.py
want 2 py practice-d/measure.py M99
py practice-d/tripwire.py
py practice-d/tripwire.py 第一次有人回 第8週 '>' 0.8 剩下 40
py practice-d/tripwire.py 平台隊做完的計畫工作 第8週 '<' 15
want 2 py practice-d/tripwire.py 部署次數 第8週 '>' 5 > /dev/null
want 0 py practice-d/check.py practice-d/solution
want 0 py practice-d/check.py practice-d/another
want 1 py practice-d/check.py practice-d/blank
want 1 py practice-d/check.py practice-d/broken
want 2 py practice-d/check.py practice-d/no-such-folder
py practice-d/mutate.py
