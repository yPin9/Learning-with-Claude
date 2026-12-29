#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch32/four_numbers.py
uv run --quiet --locked python ch32/campaign.py
uv run --quiet --locked python ch32/runway.py
