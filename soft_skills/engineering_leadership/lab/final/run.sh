#!/usr/bin/env bash
# Final：重算數字、兩份解答的帳、檢查五份資料夾、再檢查檢查器自己
cd "$(dirname "$0")/.."
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
py() { uv run --quiet python "$@"; }
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
py final/figures.py
want 2 py final/figures.py F99
py final/versions.py final/solution
py final/versions.py final/solution --last 2027-07-30
py final/versions.py final/another
want 2 py final/versions.py final/no-such-folder
want 0 py final/check.py final/solution
want 0 py final/check.py final/another
want 0 py final/check.py final/hollow
want 1 py final/check.py final/blank
want 2 py final/check.py final/no-such-folder
py final/mutate.py
