#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in availability domains correlated switch; do uv run --quiet python -m "ch23.$s"; done
