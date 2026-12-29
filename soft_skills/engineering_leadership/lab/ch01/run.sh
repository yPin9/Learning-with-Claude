#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in signals mytime lookback; do uv run --quiet python "ch01/$f.py"; done
