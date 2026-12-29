#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 用詞"; node ch13/lint_words.mjs --public app/public && { echo "原版應該要有問題"; exit 1; } || true
node ch13/lint_words.mjs --public ch13/public
echo "== 錯誤合約"; node ch13/coverage.mjs app/public ch12/public ch13/public
echo "== 四種狀態"; node ch13/states.mjs
echo "== 換語言"; node ch13/widths.mjs
echo "== 沒有弄壞 Ch 12 的行為"; node ch12/verify.mjs --public ch13/public | tail -1
