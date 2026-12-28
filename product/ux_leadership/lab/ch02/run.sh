#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python ch02/baseline.py
uv run --quiet python ch02/traps.py
node tools/repro-issues.mjs UX-01 UX-07 UX-10
