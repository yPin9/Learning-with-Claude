#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch16/cohorts.py
uv run --quiet --locked python ch16/mix.py
uv run --quiet --locked python ch16/sbg.py
uv run --quiet --locked python ch16/pitfalls.py
