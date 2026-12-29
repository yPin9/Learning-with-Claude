#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch30/capacity.py
# v0 應該不通過；通過了反而是檢查器壞掉
if uv run --quiet python ch30/strategy_check.py data/docs/strategy_v0.md; then echo "v0 不該通過"; exit 1; fi
uv run --quiet python ch30/strategy_check.py ch30/strategy_hollow.md ch30/strategy_v2.md
uv run --quiet python ch30/break_it.py
uv run --quiet python ch30/consistency.py
