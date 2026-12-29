#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch24/north_star.py
uv run --quiet --locked python ch24/weights.py
uv run --quiet --locked python ch24/flow.py
uv run --quiet --locked python ch24/push.py
