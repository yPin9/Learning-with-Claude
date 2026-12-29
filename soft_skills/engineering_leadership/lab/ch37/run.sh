#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
if uv run --quiet python ch37/announce_check.py ch37/announce_v0.md; then echo "舊公告不該通過"; exit 1; fi
uv run --quiet python ch37/announce_check.py ch37/announce_v1.md
if uv run --quiet python ch37/plan_check.py ch37/plan_v0.csv; then echo "舊順序不該通過"; exit 1; fi
uv run --quiet python ch37/plan_check.py ch37/plan_v1.csv
uv run --quiet python ch37/leak.py
uv run --quiet python ch37/dip.py
uv run --quiet python ch37/break_it.py
