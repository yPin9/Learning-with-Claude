#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in first_change code_time; do uv run --quiet python "ch03/$f.py"; done
