#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" > /dev/null || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

py practice-c/feed.py
py practice-c/shadow.py practice-c/starter
red 1 py practice-c/check.py practice-c/starter
red 2 py practice-c/check.py practice-c/沒有這個資料夾
py practice-c/shadow.py practice-c/solution
py practice-c/check.py practice-c/solution
py practice-c/_answers.py
py practice-c/teeth.py
if [ -d practice-c/mine ]; then py practice-c/check.py practice-c/mine; fi
