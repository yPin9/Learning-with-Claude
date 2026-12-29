#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in drivers cuts tags; do uv run --quiet python -m "ch28.$s"; done
