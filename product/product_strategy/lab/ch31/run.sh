#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch31/history.py
uv run --quiet --locked python ch31/sunset.py
if uv run --quiet --locked python ch31/check_sunset.py ch31/notices/draft.txt; then echo "第一版不該通過"; exit 1; fi
uv run --quiet --locked python ch31/check_sunset.py ch31/notices/final.txt
uv run --quiet --locked python ch31/check_sunset.py --teeth ch31/notices/final.txt
