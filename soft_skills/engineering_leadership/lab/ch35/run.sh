#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch35/three_years.py
# 第一版不應該通過
if uv run --quiet python ch35/sow_check.py ch35/sow_bad.md; then echo "第一版不該通過"; exit 1; fi
uv run --quiet python ch35/sow_check.py ch35/sow_good.md
uv run --quiet python ch35/break_it.py
uv run --quiet python tools/decision_check.py ch35/decision_outsource.md
