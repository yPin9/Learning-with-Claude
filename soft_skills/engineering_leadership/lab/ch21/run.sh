#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch21/ramp.py
uv run --quiet python ch21/noise.py
# 第一版一定要被抓到；沒有被抓到就是檢查器壞了
if uv run --quiet python ch21/plan_check.py ch21/plan_p42_v0.md; then echo "檢查器沒有抓到壞計畫"; exit 1; fi
uv run --quiet python ch21/plan_check.py ch21/plan_kuanting.md ch21/plan_p42.md
