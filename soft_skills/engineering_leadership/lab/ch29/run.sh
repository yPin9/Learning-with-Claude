#!/usr/bin/env bash
cd "$(dirname "$0")/.."
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
for f in before_after compare bottleneck label; do uv run --quiet python "ch29/$f.py"; done
uv run --quiet python tools/decision_check.py ch29/decision_ai.md
