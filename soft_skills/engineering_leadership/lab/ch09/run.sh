#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch09/trend.py
uv run --quiet python ch09/publish.py
