#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in health oncall deps reasons options; do uv run --quiet python "ch22/$f.py"; done
uv run --quiet python tools/decision_check.py ch22/decision_merge.md
