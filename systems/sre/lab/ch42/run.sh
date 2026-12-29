#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in rank growth check_first late_job gate; do uv run --quiet python -m "ch42.$m"; done
