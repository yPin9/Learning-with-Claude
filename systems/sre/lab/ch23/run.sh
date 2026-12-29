#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in amplify jitter ways_in ways_out; do uv run --quiet python -m "ch23.$m"; done
