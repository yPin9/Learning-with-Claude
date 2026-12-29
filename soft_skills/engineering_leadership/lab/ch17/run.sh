#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in gap options ramp budget lookback; do uv run --quiet python "ch17/$f.py"; done
uv run --quiet python tools/decision_check.py ch17/decision_headcount.md
