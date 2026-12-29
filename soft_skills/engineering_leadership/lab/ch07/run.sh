#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in who absence; do uv run --quiet python "ch07/$f.py"; done
uv run --quiet python ch07/brief_check.py ch07/brief_good.md
# 壞例子一定要變紅；沒有變紅就讓整支腳本失敗
if uv run --quiet python ch07/brief_check.py ch07/brief_vague.md; then echo "壞例子沒有被擋下"; exit 1; fi
