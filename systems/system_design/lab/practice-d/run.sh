#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

py practice-d/tco.py
py practice-d/tco.py 大象=1
red 1 py practice-d/check.py practice-d/starter.md
py practice-d/explore.py
py practice-d/check.py practice-d/solution.md
py practice-d/check.py practice-d/opposite.md
py practice-d/teeth.py
red 2 py practice-d/check.py practice-d/沒有這個檔案.md
if [ -f practice-d/mine.md ]; then py practice-d/check.py practice-d/mine.md; fi
