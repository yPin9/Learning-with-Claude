#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch31/rfcs.py
uv run --quiet python ch31/wait.py
if uv run --quiet python ch31/rights_check.py ch31/rights_v0.csv; then echo "舊表不該通過"; exit 1; fi
uv run --quiet python ch31/rights_check.py ch31/rights.csv
uv run --quiet python ch31/break_it.py
