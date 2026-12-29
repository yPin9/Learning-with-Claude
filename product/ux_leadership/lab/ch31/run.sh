#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 前端擋不住的重送"; node ch31/resend.mjs
echo "== 同一個鍵的九種情況"; node ch31/keys.mjs
echo "== 樂觀更新用在會衝突的操作"; node ch31/optimistic.mjs
echo "== 體驗 SLI 與錯誤預算"; uv run --quiet python ch31/sli.py
