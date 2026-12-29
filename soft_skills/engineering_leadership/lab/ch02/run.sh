#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python tools/decision_check.py ch02/rotation_draft.md
for f in calibration resolvable tripwire; do uv run --quiet python "ch02/$f.py"; done
