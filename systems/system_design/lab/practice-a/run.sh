#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

red 1 py practice-a/check.py practice-a/starter.md
py practice-a/check.py practice-a/solution.md
py practice-a/check.py practice-a/hollow.md
py practice-a/teeth.py
red 2 py practice-a/check.py practice-a/沒有這個檔案.md
if [ -f practice-a/mine.md ]; then py practice-a/check.py practice-a/mine.md; fi
