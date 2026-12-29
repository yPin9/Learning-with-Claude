#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in tco sensitivity watch; do uv run --quiet python -m "ch27.$s"; done
