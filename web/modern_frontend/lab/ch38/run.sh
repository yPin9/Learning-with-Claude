#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
NOW="ch15/app ch16/app ch17/app ch18/app ch21/app ch22/app"
node node_modules/typescript/bin/tsc -p ch38
for extra in ch38/app ch38/window ch38/leak ch38/watch; do node tools/typecheck.ts $NOW $extra; done
echo "-- 五種版本要做多少事"; node ch38/cost.ts
echo "-- 時間在哪些函式"; node ch38/widest.ts
echo "-- React 自己的量測"; node ch38/react.ts
echo "-- 虛擬清單弄壞了什麼"; node ch38/window.ts
echo "-- 虛擬清單有沒有讓舊問題回來"; node tools/repro.ts FE-02 FE-04 FE-11 --expect-fixed $(printf -- '--overlay %s ' $NOW ch38/window)
echo "-- 記憶體"; node ch38/leak.ts
