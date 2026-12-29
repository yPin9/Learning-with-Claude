#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch30/exposed.py
uv run --quiet --locked python ch30/respond.py
uv run --quiet --locked python ch30/game.py
uv run --quiet --locked python ch30/tripwire.py
