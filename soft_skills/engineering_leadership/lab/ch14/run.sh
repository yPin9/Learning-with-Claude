#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in bands raises; do uv run --quiet python "ch14/$f.py"; echo; done
