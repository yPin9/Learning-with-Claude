#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
echo "== rehearse.mjs"; node ch17/rehearse.mjs
echo "== summarize.py"; uv run --quiet python ch17/summarize.py
echo "== assist.py"; uv run --quiet python ch17/assist.py
echo "== 空白紀錄表"; uv run --quiet python ch17/summarize.py ch17/sheet_blank.csv 2>&1 && exit 1 || true
