#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in unpack paired game detect; do uv run --quiet python "ch26/$f.py"; done
uv run --quiet python tools/decision_check.py ch26/decision_retire.md
