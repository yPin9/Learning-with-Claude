#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

py ch38/loss.py
py ch38/slower.py
red 1 py -m ch38.onepager_lint ch38/v1-engineer.md
py -m ch38.onepager_lint ch38/for-ceo.md
py -m ch38.onepager_lint ch38/misleading.md
py ch38/teeth.py
red 2 py -m ch38.onepager_lint ch38/沒有這份.md
