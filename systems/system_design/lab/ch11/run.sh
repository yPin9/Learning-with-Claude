#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in worth capacity layers break_even; do uv run --quiet python -m "ch11.$s"; done
