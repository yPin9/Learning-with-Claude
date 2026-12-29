#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in flow_table curve limit shield noise trial; do uv run --quiet python "ch23/$f.py"; done
uv run --quiet python tools/decision_check.py ch23/decision_wip.md
