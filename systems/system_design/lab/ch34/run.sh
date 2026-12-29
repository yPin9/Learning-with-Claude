#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
red() { local want=$1; shift; local rc=0; "$@" || rc=$?; [ "$rc" = "$want" ] || { echo "預期結束碼 ${want}，得到 ${rc}：$*"; exit 1; }; }

py ch34/risk.py
py -m ch34.doc_lint ch34/changes-v1.md
py ch34/walk.py
py -m ch34.doc_lint ch34/changes-v2.md
py -m ch34.review
py ch34/teeth.py
red 2 py -m ch34.doc_lint ch34/沒有這份.md
bash ch34/pg.sh
