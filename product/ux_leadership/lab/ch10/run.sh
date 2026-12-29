#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 現行導覽"; node ch10/nav.mjs
echo "== 資料可重現"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
uv run --quiet python ch10/gen.py "$T"
for f in card_sort.csv tree_test.csv; do cmp "$T/$f" "ch10/$f"; done; echo "兩份 CSV 和 repo 裡的完全相同"
echo "== 卡片分類"; uv run --quiet python ch10/cards.py
echo "== 樹狀測試"; uv run --quiet python ch10/tree.py
echo "== 樣本數"; PYTHONDONTWRITEBYTECODE=1 uv run --quiet python ch10/sample_size.py
