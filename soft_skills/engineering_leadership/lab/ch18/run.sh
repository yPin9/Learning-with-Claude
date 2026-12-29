#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in lenient gut robust; do uv run --quiet python "ch18/$f.py"; done
