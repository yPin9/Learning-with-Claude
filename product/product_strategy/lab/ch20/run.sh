#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch20/motions.py
uv run --quiet --locked python ch20/capacity.py
