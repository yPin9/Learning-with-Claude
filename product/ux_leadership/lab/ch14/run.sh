#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 對比"; node ch14/contrast.mjs '#aaa' '#fff'; node ch14/contrast.mjs
echo "== 瞇眼測試"; node ch14/squint.mjs ch13/public ch14/public
echo "== 版面"; node ch14/layout.mjs app/public ch13/public ch14/public
echo "== 色覺"; node ch14/cvd.mjs
echo "== axe 的 color-contrast"; node ch14/axe.mjs app/public ch13/public ch14/public
echo "== 沒有弄壞 Ch 12 的行為"; node ch12/verify.mjs --public ch14/public | tail -1
