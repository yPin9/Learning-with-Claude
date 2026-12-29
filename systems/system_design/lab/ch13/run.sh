#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in split poison fresh_first; do uv run --quiet python -m "ch13.$s"; done
