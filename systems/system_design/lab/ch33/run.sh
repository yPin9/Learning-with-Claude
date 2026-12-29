#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
py ch33/model.py
echo
rc=0; py ch33/drift.py || rc=$?
[ "$rc" = 1 ] || { echo "圖和程式應該對不上，得到 ${rc}"; exit 1; }
py ch33/teeth.py
py ch33/whatif.py
