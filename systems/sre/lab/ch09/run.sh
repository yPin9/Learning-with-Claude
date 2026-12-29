#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch09.explode
uv run --quiet python -m ch09.log_bill
uv run --quiet python -m ch09.prom_load     # 沒有 prometheus 時以 77 結束（這一段沒有測）
