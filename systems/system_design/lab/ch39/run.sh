#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

py -m ch39.tape ch39/tape-1.md ch39/tape-2.md
echo; py ch39/clock.py --fast
echo; red 1 py ch39/numbers.py --answers ch39/numbers.csv
echo; blank=$(mktemp); trap 'rm -f "$blank"' EXIT; echo "id,guess" > "$blank"; red 2 py ch39/numbers.py --answers "$blank"
