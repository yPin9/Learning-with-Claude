#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch33/demand.py
uv run --quiet python ch33/breakeven.py
if uv run --quiet python ch33/card_check.py ch33/card_v0.md; then echo "舊卡片不該通過"; exit 1; fi
uv run --quiet python ch33/card_check.py ch33/card_v1.md
uv run --quiet python ch33/break_it.py
