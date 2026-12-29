#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch29/launch.py
uv run --quiet --locked python ch29/steady.py
uv run --quiet --locked python ch29/when.py
uv run --quiet --locked python ch29/denominators.py
uv run --quiet --locked python ch29/placebo.py
uv run --quiet --locked python ch29/table.py
