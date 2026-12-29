#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 多出來的 6 欄"; node ch12/cost.mjs
echo "== 日期與時間的寫法"; node ch12/parse_demo.mjs
echo "== 復原"; node ch12/undo_demo.mjs
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
node ch12/verify.mjs --public app/public > "$T/old" & old=$!
node ch12/verify.mjs --public ch12/public > "$T/new" & new=$!
if wait $old; then echo "原版應該要沒過"; exit 1; fi
wait $new || { cat "$T/new"; exit 1; }
echo "== 改之前"; cat "$T/old"
echo "== 改之後"; cat "$T/new"
