#!/usr/bin/env bash
# 練習 C：重算數字、檢查三份資料夾、再檢查檢查器自己
cd "$(dirname "$0")/.."
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
py() { uv run --quiet python "$@"; }
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
py practice-c/facts.py
py practice-c/rank.py 1 1 1 1
py practice-c/rank.py 1 0 1 1
want 2 py practice-c/rank.py 1 1
want 0 py practice-c/check.py practice-c/solution
want 1 py practice-c/check.py practice-c/blank
want 1 py practice-c/check.py practice-c/broken
want 2 py practice-c/check.py practice-c/no-such-folder
want 0 py practice-c/exercise_check.py practice-c/exercise
cp -r practice-c/exercise "$tmp/leak"; cp practice-c/exercise/fixed_all.py "$tmp/leak/app.py"
echo "[把題目換成已經修好的版本，應該被拒絕]"
want 1 py practice-c/exercise_check.py "$tmp/leak"
py practice-c/mutate.py
