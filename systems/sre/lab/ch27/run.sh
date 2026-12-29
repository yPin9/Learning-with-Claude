#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in plan autoscale cost; do
  uv run --quiet python -m "ch27.$m"
done
