#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 凍結的模型輸出（ai_pm 課程）"; node ch15/frozen.mjs
echo "== 自動到什麼程度"; node ch15/decide.mjs
echo "== 提案還是自動"; node ch15/cost.mjs
echo "== 四種畫面"; node ch15/screens.mjs
