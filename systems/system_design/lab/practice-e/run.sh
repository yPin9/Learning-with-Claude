#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

py practice-e/sizes.py
red 1 py practice-e/check.py practice-e/starter
py practice-e/draw.py practice-e/solution
py practice-e/check.py practice-e/solution
py practice-e/check.py practice-e/other
py practice-e/teeth.py
red 2 py practice-e/check.py practice-e/沒有這個資料夾
if [ -d practice-e/mine ]; then py practice-e/check.py practice-e/mine; fi
