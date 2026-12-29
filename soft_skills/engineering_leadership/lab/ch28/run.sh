#!/usr/bin/env bash
cd "$(dirname "$0")/.."
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch28/remote.py
uv run --quiet python ch28/handoff.py
uv run --quiet python tools/decision_check.py ch28/decision_place.md
