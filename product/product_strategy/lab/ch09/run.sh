#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for f in one_percent cost_plus knobs; do uv run --quiet --locked python "ch09/$f.py"; done
