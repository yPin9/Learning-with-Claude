#!/usr/bin/env bash
# Ch 34：復原時間的關鍵路徑、四種策略的打平點。純計算，約 1 秒。
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch34.rto
uv run --quiet python -m ch34.options
