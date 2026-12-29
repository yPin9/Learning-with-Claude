#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python ch01/options.py
uv run --quiet python -m ch01.tripwire
uv run --quiet python ch01/decisions.py
