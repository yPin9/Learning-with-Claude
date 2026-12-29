#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
py() { PYTHONDONTWRITEBYTECODE=1 uv run --quiet python "$@"; }
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
want 0 py practice-c/play.py practice-c/solution --replay
want 0 py practice-c/check.py practice-c/solution
want 0 py practice-c/check.py practice-c/another
want 1 py practice-c/check.py practice-c/broken
want 2 py practice-c/check.py practice-c/blank
want 2 py practice-c/check.py practice-c/no-such-folder
cp -R practice-c/blank "$tmp/mine"
printf '圖\n\n先看\n\n宣告\n兩邊都有回報\n名單 變更\n關開關 北離線 南熱點\n有依據\n\n\n等\n\n南離線\n名單好了\n\n\n等\n\n\n等\n' \
  | want 0 py practice-c/play.py "$tmp/mine" > /dev/null          # 用管線模擬一位玩家
cp -R practice-c/blank "$tmp/half"                                # 中途離開，再接著演
printf '圖\n\n先看\n' | want 2 py practice-c/play.py "$tmp/half" > /dev/null
[ ! -e "$tmp/half/decisions.csv" ] || { echo "沒演完不能留下 decisions.csv" >&2; exit 1; }
printf '\n宣告\n接著演\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n' | want 0 py practice-c/play.py "$tmp/half" > /dev/null
[ "$(sed -n 2p "$tmp/half/decisions.csv" | tr -d '\r')" = "18:32,圖,,先看" ] || { echo "接著演時弄丟了前面的決定" >&2; exit 1; }
[ "$(wc -l < "$tmp/mine/decisions.csv")" -eq 8 ] || { echo "演練沒有存下七個時刻" >&2; exit 1; }
want 2 py practice-c/play.py "$tmp/mine" < /dev/null              # 不能覆蓋演過的紀錄
want 1 py practice-c/check.py "$tmp/mine" | tail -1               # 只演、不寫文件不能通過
py practice-c/mutate.py
py practice-c/play.py --compare
