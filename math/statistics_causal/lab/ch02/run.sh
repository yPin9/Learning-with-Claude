#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in count simulate sweep flip two odds threshold; do echo "== $s.py"; uv run --quiet python ch02/$s.py; done
echo "== simulate.py --wrong（故意用錯公式，應該變紅）"
if uv run --quiet python ch02/simulate.py --wrong; then echo "檢查沒有牙齒"; exit 1; fi
