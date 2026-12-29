#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in counter averages buckets fanout; do uv run --quiet python -m "ch08.$m"; done
bash tools/need-prom.sh || exit $?          # 沒有 promtool：前面照常印，最後以 77 結束（這一段沒有測）
uv run --quiet python -m ch08.prom_check
