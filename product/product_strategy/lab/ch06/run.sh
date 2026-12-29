#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch06/alternatives.py
uv run --quiet --locked python ch06/winloss.py
uv run --quiet --locked python ch06/clock.py
uv run --quiet --locked python ch06/next_calls.py
