#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

py final/facts.py
red 1 py final/check.py final/starter
py practice-e/draw.py final/solution
py final/check.py final/solution
py final/check.py final/decline
py final/teeth.py
red 2 py final/check.py final/沒有這個資料夾
if [ -d final/mine ]; then py final/check.py final/mine; fi
