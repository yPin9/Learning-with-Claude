#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch06.payback
uv run --quiet python -m ch06.policy
# 寫得含糊的政策必須被退回；如果它通過，這支腳本要失敗
if uv run --quiet python -m ch06.policy ch06/vague.json; then echo "含糊的政策竟然通過了" >&2; exit 1; fi
uv run --quiet python -m ch06.compare
uv run --quiet python -m ch06.features
