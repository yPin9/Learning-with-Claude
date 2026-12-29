#!/usr/bin/env bash
# 練習 E：重算數字、三個版本的帳、檢查四份資料夾、再檢查檢查器自己
cd "$(dirname "$0")/.."
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
py() { uv run --quiet python "$@"; }
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
py practice-e/facts.py
want 2 py practice-e/facts.py F99
py practice-e/plan.py practice-e/solution
py practice-e/plan.py practice-e/another
want 2 py practice-e/plan.py practice-e/no-such-folder
want 0 py practice-e/check.py practice-e/solution
want 0 py practice-e/check.py practice-e/another
want 1 py practice-e/check.py practice-e/blank
want 1 py practice-e/check.py practice-e/broken
want 2 py practice-e/check.py practice-e/no-such-folder
py practice-e/mutate.py
