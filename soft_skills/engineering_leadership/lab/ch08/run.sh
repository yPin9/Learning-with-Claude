#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch08/audit.py
uv run --quiet python ch08/redo.py ch08/plan_good.csv
# 壞計畫一定要變紅；沒有變紅就讓整支腳本失敗
if uv run --quiet python ch08/redo.py ch08/plan_bad.csv; then echo "壞計畫沒有被擋下"; exit 1; fi
uv run --quiet python tools/decision_check.py ch08/decision_time.md
