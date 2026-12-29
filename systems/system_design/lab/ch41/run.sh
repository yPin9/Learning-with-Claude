#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

py -m ch41.agreement
echo; red 1 py -m ch41.anchors ch41/rubric-bad.md
py -m ch41.anchors ch41/rubric-good.md
py -m ch41.anchors ch41/rubric-trap.md
red 2 py -m ch41.anchors ch41/沒有這份.md
