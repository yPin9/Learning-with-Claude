#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch36/promises.py
# 兩份第一版都不應該通過
if uv run --quiet python ch31/rights_check.py ch36/rights_v0.csv; then echo "第一版決策權不該通過"; exit 1; fi
uv run --quiet python ch31/rights_check.py ch36/rights_promises.csv
if uv run --quiet python ch36/promise_check.py ch36/ticket_v0.md; then echo "第一版承諾單不該通過"; exit 1; fi
uv run --quiet python ch36/promise_check.py ch36/ticket_v1.md
uv run --quiet python ch36/break_it.py
uv run --quiet python tools/decision_check.py ch36/decision_promises.md
