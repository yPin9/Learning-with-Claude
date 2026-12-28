#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for s in evidence overlap severity versus_test; do echo "== $s.py"; uv run --quiet python "ch16/$s.py"; done
echo "== axe_scan.mjs"; node ch16/axe_scan.mjs
echo "== walkthrough.mjs"; node ch16/walkthrough.mjs
