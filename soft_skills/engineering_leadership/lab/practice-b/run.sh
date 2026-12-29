#!/usr/bin/env bash
# 練習 B：重算分數、檢查三份資料夾、再檢查檢查器自己
cd "$(dirname "$0")/.."
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
py() { uv run --quiet python "$@"; }
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
py practice-b/gaps.py
want 0 py practice-b/check.py practice-b/solution
want 1 py practice-b/check.py practice-b/blank
want 1 py practice-b/check.py practice-b/broken
want 2 py practice-b/check.py practice-b/no-such-folder
py practice-b/mutate.py
