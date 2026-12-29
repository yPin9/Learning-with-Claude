#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch04.measure_points
uv run --quiet python -m ch04.valid_events
uv run --quiet python -m ch04.correctness
