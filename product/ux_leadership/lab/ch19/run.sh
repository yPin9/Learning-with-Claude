#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in analyze aa peek size simpson interfere; do echo "== $s.py"; uv run --quiet python ch19/$s.py; done
