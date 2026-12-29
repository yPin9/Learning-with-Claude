#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch22
node tools/typecheck.ts ch15/app ch16/app ch17/app ch18/app ch21/app ch22/app
node ch22/cells.ts
node ch22/tree.ts
node ch22/keys.ts
node ch22/announce.ts
node ch22/audit.ts
echo "-- FE-11，疊上 ch22/app 之前"
node tools/repro.ts FE-11 --overlay ch18/app
echo "-- 六個 overlay 疊在一起，13 條全部重跑"
node tools/repro.ts --overlay ch15/app --overlay ch16/app --overlay ch17/app --overlay ch18/app --overlay ch21/app --overlay ch22/app
