#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch16/audit.py
uv run --quiet python ch16/power.py
uv run --quiet python ch16/controls.py ch16/controls_good.csv
if uv run --quiet python ch16/controls.py ch16/controls_bad.csv; then
  echo "檢查器沒有擋下壞例子" >&2; exit 1
fi
