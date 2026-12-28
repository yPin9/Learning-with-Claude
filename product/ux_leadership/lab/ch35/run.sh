#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
grep -c "<nav>" app/public/*.html
echo
uv run --quiet python ch35/cuts.py
echo
uv run --quiet python ch35/future.py
echo
uv run --quiet python ch35/channels.py
