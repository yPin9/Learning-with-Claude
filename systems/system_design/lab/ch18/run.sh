#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

py -m ch18.situations
py -m ch18.paging
red 1 py -m ch18.contract
py -m ch18.contract ch18/examples/one.json ch18/examples/unknown.json ch18/examples/returned.json
py -m ch18.lies
py -m ch18.idem
py -m ch18.limits
py -m ch18.gap
