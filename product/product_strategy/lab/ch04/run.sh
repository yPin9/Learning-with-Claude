#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch04/sizing.py
# 比例填錯單位時必須停下來；沒有停就代表檢查壞了
if uv run --quiet --locked python ch04/sizing.py --percent; then echo "沒有抓到填錯單位的比例"; exit 1; fi
uv run --quiet --locked python ch04/sensitivity.py
uv run --quiet --locked python ch04/reach.py
