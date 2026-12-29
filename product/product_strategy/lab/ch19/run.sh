#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch19/loops.py
uv run --quiet --locked python ch19/cycle.py
uv run --quiet --locked python ch19/paid.py
