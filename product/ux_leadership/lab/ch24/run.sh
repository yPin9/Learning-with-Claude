#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch24/queue_sim.py curve
echo
uv run --quiet python ch24/queue_sim.py ways
echo
uv run --quiet python ch24/queue_sim.py hire
echo
uv run --quiet python ch24/inventory.py
