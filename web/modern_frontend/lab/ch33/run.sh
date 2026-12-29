#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch33
node ch33/types.ts
echo "-- 直接呼叫"
node ch33/attack.ts
echo "-- 外洩掃描"
node ch33/scan.ts
echo "-- 閉包與 bind"
node ch33/closure.ts
echo "-- 別的網站"
node ch33/csrf.ts
echo "-- 快取"
node ch33/cache.ts
echo "-- 傳輸協定的副本"
node ch33/copies.ts
