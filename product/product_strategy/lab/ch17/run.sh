#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch17/seven_ratios.py
uv run --quiet --locked python ch17/premises.py
uv run --quiet --locked python ch17/cash.py
uv run --quiet --locked python ch17/marginal.py
