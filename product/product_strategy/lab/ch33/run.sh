#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch33/layers.py
uv run --quiet --locked python ch33/close.py
