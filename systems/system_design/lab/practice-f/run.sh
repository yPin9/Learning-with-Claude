#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

py practice-f/coach.py --fast
red 1 py practice-f/check.py practice-f/starter
py -m ch39.tape practice-f/solution/tape.md
py practice-f/check.py practice-f/solution
py practice-f/look.py
py practice-f/compare.py practice-f/solution
py practice-f/teeth.py
red 2 py practice-f/check.py practice-f/沒有這個資料夾
if [ -d practice-f/mine ]; then py practice-f/check.py practice-f/mine; fi
