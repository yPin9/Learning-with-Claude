#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in chain flow; do uv run --quiet python -m "ch21.$s"; done
