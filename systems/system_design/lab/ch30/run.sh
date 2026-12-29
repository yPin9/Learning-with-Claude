#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
py ch30/enumerate.py
py ch30/copies.py
rc=0; py ch30/dfd_lint.py ch30/nodes.csv ch30/flows_now.csv || rc=$?
[ "$rc" = 1 ] || { echo "現況圖應該要變紅，得到 ${rc}"; exit 1; }
py ch30/dfd_lint.py ch30/nodes_next.csv ch30/flows_next.csv
py ch30/teeth.py
