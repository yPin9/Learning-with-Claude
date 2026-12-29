#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch05/speed.py
uv run --quiet python ch05/classify.py
uv run --quiet python ch05/classify.py ch05/rewritten.csv
