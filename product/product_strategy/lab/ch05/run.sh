#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch05/segments.py
uv run --quiet --locked python ch05/fishing.py
uv run --quiet --locked python ch05/icp.py
