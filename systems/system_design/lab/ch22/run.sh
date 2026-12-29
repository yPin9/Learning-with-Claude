#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in bulkhead quota adapter health; do uv run --quiet python -m "ch22.$s"; done
