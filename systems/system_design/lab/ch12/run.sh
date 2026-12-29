#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in race notice stampede cold; do uv run --quiet python -m "ch12.$s"; done
