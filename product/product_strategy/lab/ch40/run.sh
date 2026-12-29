#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch40/cadence.py
uv run --quiet --locked python ch40/triggers.py
if uv run --quiet --locked python ch40/triggers.py hollow.csv; then echo "錯誤：這張不該通過"; exit 1; fi
uv run --quiet --locked python ch40/journal.py
