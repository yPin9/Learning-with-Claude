#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in lifecycle gone where_is_it; do uv run --quiet python -m "ch17.$s"; done
