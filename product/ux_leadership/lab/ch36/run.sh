#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch36/skill_gap.py
echo
uv run --quiet python ch36/validity.py
echo
uv run --quiet python ch36/agree.py
uv run --quiet python ch36/raters.py
