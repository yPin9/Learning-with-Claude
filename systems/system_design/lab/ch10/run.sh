#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in fit search zoo; do uv run --quiet python -m "ch10.$s"; done
