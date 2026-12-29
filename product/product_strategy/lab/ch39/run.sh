#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch39/week.py
if uv run --quiet --locked python ch39/plan.py 2027-04-draft 2027-04-nobody; then echo "錯誤：這兩張不該通過"; exit 1; fi
uv run --quiet --locked python ch39/plan.py 2027-04-final
