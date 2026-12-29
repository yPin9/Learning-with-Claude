#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch27/japan.py
uv run --quiet --locked python ch27/rules.py
uv run --quiet --locked python ch27/next_step.py
