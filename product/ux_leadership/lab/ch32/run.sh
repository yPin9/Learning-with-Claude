#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
node ch32/teeth.mjs > "$T/teeth" 2>&1 & teeth=$!
echo "== 掃描"; node ch32/scan.mjs
echo "== 只用鍵盤"; node ch32/walk.mjs app/public ch32/public
echo "== 無障礙樹"; node ch32/tree.mjs
echo "== 弄壞再驗證"; wait $teeth || { cat "$T/teeth"; exit 1; }; cat "$T/teeth"
echo "== 符合性清單"; node ch32/acr.mjs
echo "== 沒有弄壞 Ch 12、Ch 13"; node ch12/verify.mjs --public ch32/public | tail -1; node ch13/lint_words.mjs --public ch32/public
