#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch37/incentives.py
uv run --quiet --locked python ch37/luck.py
uv run --quiet --locked python ch37/votes.py
