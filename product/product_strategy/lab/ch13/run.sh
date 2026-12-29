#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for f in discounts policy promo; do uv run --quiet --locked python "ch13/$f.py"; done
