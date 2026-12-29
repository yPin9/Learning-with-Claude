#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in record backtest forecast buffer remaining; do uv run --quiet python "ch24/$f.py"; done
uv run --quiet python tools/decision_check.py ch24/decision_redate.md
