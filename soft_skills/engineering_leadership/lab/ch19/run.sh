#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in attrition scenario check_exercise; do uv run --quiet python "ch19/$f.py"; done
