#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in cost runway plans spread freeze one_more; do uv run --quiet python "ch34/$f.py"; done
# 漏了「誰付代價」的計畫不應該算得出來
if out=$(uv run --quiet python ch34/plans.py ch34/plans_bad.csv 2>&1); then echo "壞計畫不該通過"; exit 1; fi
echo "✗ plans_bad.csv：${out##*ValueError: }"
uv run --quiet python tools/decision_check.py ch34/decision_plan.md
