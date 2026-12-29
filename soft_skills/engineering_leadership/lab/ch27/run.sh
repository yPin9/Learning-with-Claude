#!/usr/bin/env bash
cd "$(dirname "$0")/.."
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
py() { uv run --quiet python "$@"; }
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
py ch27/cost.py
py ch27/blocks.py
py ch27/experiment.py
echo "[既有文件]"
want 1 py ch27/doccheck.py data/docs/*.md
echo "[日誌那件事的四份文件]"
want 1 py ch27/doccheck.py ch27/docs/*.md
want 2 py ch27/doccheck.py ch27/docs/no-such.md
py tools/decision_check.py ch27/decision_meetings.md
