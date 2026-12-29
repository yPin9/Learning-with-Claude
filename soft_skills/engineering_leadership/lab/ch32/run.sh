#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in budget interest verify; do uv run --quiet python "ch32/$f.py"; done
uv run --quiet python tools/decision_check.py ch32/decision_rollback.md
