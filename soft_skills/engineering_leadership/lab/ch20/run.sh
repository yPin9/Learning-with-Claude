#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in funnel threshold offers; do uv run --quiet python "ch20/$f.py"; done
