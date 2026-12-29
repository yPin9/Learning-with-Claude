#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch35
node tools/typecheck.ts ch35/app ch35/oops
echo "-- 誰佔了多少"
node ch35/who.ts
echo "-- 刪得掉與刪不掉"
node ch35/shake.ts
echo "-- FE-10 前後"
node tools/repro.ts FE-10
node tools/repro.ts FE-10 --overlay ch35/app --expect-fixed
echo "-- 載不到的時候"
node ch35/fail.ts
echo "-- 什麼時候開始下載"
node ch35/early.ts
echo "-- 改一行要重新下載多少"
node ch35/cache.ts
echo "-- 大小預算"
node ch35/gate.ts
echo "-- 疊上前面各章"
node ch35/stack.ts
