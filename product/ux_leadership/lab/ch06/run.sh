#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in discovery interval survivors; do uv run --quiet python "ch06/$f.py"; done
