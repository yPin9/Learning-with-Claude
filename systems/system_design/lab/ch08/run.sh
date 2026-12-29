#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python ch08/cutoff.py
uv run --quiet python ch08/lag.py
