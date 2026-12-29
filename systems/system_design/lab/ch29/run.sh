#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in tenants elephant steps; do uv run --quiet python -m "ch29.$s"; done
