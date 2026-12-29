#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch34/assumptions.py
uv run --quiet --locked python ch34/six_million.py
uv run --quiet --locked python ch34/scenarios.py
