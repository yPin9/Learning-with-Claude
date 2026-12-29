#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch40/facts.py
if uv run --quiet python ch40/memo_check.py data/docs/board_memo_v0.md; then echo "v0 不該通過"; exit 1; fi
uv run --quiet python ch40/memo_check.py ch40/board_memo_v1.md
uv run --quiet python ch40/risk_check.py ch40/risks.csv
uv run --quiet python ch40/half.py
uv run --quiet python ch40/break_it.py
