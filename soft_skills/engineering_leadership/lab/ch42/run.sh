#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
echo "== 去年的表（應該失敗）"
if uv run --quiet python ch42/coverage.py ch42/table_2026.csv; then echo "不該通過"; exit 1; fi
echo "== 今年的表"
uv run --quiet python ch42/coverage.py
echo "== 十四個月的決定"
uv run --quiet python ch42/review.py
echo "== 弄壞它"
uv run --quiet python ch42/break_it.py
uv run --quiet python tools/decision_check.py ch42/decision_tiebreak.md
