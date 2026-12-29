#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 願望清單版要失敗"
if uv run --quiet python ch38/check_plan.py ch38/plan_wishlist.csv; then echo "檢查沒有牙齒"; exit 1; fi
echo "== PO 與 CTO 的計畫一起算"
uv run --quiet python ch38/check_plan.py ch38/plan_po.csv ch38/plan_cto.csv
echo "== 把 T3 提前到第二個月試試看"
if uv run --quiet python ch38/check_plan.py --move T3=60 ch38/plan_po.csv ch38/plan_cto.csv; then echo "檢查沒有牙齒"; exit 1; fi
echo "== 停損條件看得出來嗎"
uv run --quiet python ch38/can_you_tell.py
