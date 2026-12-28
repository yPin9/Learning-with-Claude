#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch26/review.py quiz
echo
uv run --quiet python ch26/review.py who
echo
uv run --quiet python ch26/tradeoff.py
echo
# minutes.md 故意缺東西，檢查器應該失敗；沒有失敗才是問題
if uv run --quiet python ch26/check_decision.py ch26/decisions/minutes.md; then echo "檢查器沒有抓到 minutes.md"; exit 1; fi
echo
uv run --quiet python ch26/check_decision.py ch26/decisions/DR-001.md ch26/decisions/hollow.md
