#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in plans order write_cost wide latest keys guess; do uv run --quiet python -m "ch09.$s"; done
