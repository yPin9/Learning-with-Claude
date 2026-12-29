#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

py ch32/trigger_2020.py
py -m ch32.adr_lint --today 2027-01-04 ch32/adr
py -m ch32.adr_lint --today 2027-01-04 ch32/hollow
red 1 py -m ch32.adr_lint --today 2027-01-22 ch32/broken
red 1 py -m ch32.adr_lint --today 2027-07-01 ch32/adr
py -m ch32.adr_lint --today 2027-01-04 ch32/ai
py ch32/sources.py ch32/adr/0003-notify-inline.md ch32/ai/0003-draft.md
py ch32/teeth.py
red 2 py -m ch32.adr_lint ch32/沒有這個資料夾
