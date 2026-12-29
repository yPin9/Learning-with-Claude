#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in replay derive inc24; do uv run --quiet python -m "ch12.$m"; done
bash tools/need-prom.sh || exit $?          # 沒有 promtool：前面照常印，最後以 77 結束（規則測試沒有測）
uv run --quiet python -m ch12.prom
