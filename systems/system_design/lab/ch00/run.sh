#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python ch00/check.py
uv run --quiet python -m unittest discover -s tests -b 2>&1 | grep -E '^(OK|FAILED)'
uv run --quiet python ch00/by_hand.py
uv run --quiet python ch00/trust.py
uv run --quiet python ch00/broken.py
uv run --quiet python ch00/seeds.py
