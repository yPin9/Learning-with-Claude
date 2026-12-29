#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch39/channel.py
uv run --quiet python ch39/compare.py
if uv run --quiet python ch39/update_check.py ch39/updates_v0.md; then echo "舊更新不該通過"; exit 1; fi
uv run --quiet python ch39/update_check.py ch39/updates_v1.md
uv run --quiet python ch39/break_it.py
