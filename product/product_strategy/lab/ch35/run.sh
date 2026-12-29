#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch35/staged.py
uv run --quiet --locked python ch35/gates.py
