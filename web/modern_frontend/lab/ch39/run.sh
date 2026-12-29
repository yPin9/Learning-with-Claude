#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch39
echo "-- 編譯前後"; node ch39/compile.ts
echo "-- 編譯器處理了哪些函式：v1"; node ch39/report.ts
echo "-- 規則樣本"; node ch39/report.ts ch39/rules.tsx
echo "-- 現況"; node ch39/report.ts ch15/app ch16/app ch17/app ch18/app ch21/app ch22/app
echo "-- memo 擋不住與擋過頭"; node ch39/fail.ts
echo "-- 排程板"; node ch39/runs.ts
# 量時間的 ch39/cost.ts 不放在這裡：它要單獨跑，旁邊沒有別的工作時數字才有意義。
