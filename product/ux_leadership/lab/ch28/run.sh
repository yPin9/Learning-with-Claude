#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
echo "== token → CSS 變數"; node ch28/build.mjs "$T"
echo "== token 層的對比檢查"; node ch28/contrast.mjs
echo "== 試著把主要動作改成淺藍"; node ch28/contrast.mjs --set color.action=palette.blue-300 | grep -v ^通過 || true
echo "== 元件驗證"; node ch28/verify.mjs
echo "== 改一個 token"; node ch28/one-token.mjs
