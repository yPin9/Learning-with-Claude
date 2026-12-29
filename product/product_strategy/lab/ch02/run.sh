#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch02/four_groups.py
uv run --quiet --locked python ch02/baseline.py
# 多算一個月，核對必須失敗；沒有失敗就代表檢查壞了
if uv run --quiet --locked python ch02/baseline.py --from 2025-12; then echo "核對沒有抓到多算的月份"; exit 1; fi
uv run --quiet --locked python ch02/snapshot.py
uv run --quiet --locked python ch02/reasons.py
