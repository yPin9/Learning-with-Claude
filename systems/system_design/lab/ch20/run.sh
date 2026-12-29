#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

py -m ch20.cochange
py -m ch20.latency_tax
red 1 py -m ch20.walls ch20/app
red 2 py -m ch20.walls ch20/沒有這個資料夾
