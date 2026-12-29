#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python ch04/by_hand.py
uv run --quiet python ch04/estimate.py
uv run --quiet python ch04/reconcile.py
