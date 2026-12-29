#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch07.chain
uv run --quiet python -m ch07.correlated
uv run --quiet python -m ch07.cycles
# 有循環的圖要以失敗結束
if uv run --quiet python -m ch07.cycles ch07/recovery.json >/dev/null; then echo "有循環卻通過了" >&2; exit 1; fi
uv run --quiet python -m ch07.people
