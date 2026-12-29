#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in cadence broken_link repo; do uv run --quiet python "ch07/$f.py"; done
