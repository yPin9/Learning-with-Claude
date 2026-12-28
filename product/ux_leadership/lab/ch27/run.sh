#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 同一頁，四種產生方式"; node ch27/render.mjs
echo "== 換頁、返回、斷網"; node ch27/focus.mjs
echo "== 替代時段：四種 API 形狀"; node ch27/slots.mjs
