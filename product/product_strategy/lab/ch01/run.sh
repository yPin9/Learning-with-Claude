#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch01/six_numbers.py
uv run --quiet --locked python ch01/six_numbers.py --ask
uv run --quiet --locked python ch01/roads.py
uv run --quiet --locked python ch01/budgets.py
