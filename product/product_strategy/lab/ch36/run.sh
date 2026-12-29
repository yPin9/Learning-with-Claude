#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch36/zopa.py
uv run --quiet --locked python ch36/one_shot.py
uv run --quiet --locked python ch36/terms.py
if uv run --quiet --locked python ch36/give_get.py ch36/drafts/first.csv; then echo "錯誤：第一版不該通過"; exit 1; fi
uv run --quiet --locked python ch36/give_get.py ch36/drafts/final.csv ch36/drafts/hollow.csv
empty=$(mktemp); head -1 ch36/drafts/first.csv > "$empty"
if uv run --quiet --locked python ch36/give_get.py "$empty" > /dev/null; then echo "錯誤：空清單不該通過"; exit 1; fi
rm -f "$empty"; echo "[空清單] 不通過"
