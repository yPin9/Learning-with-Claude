#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in follow_up time_cost; do uv run --quiet python "ch04/$f.py"; done
