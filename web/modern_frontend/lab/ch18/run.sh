#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch18
node ch18/slots.ts
node ch18/rules.ts
echo "-- FE-04，疊上 ch18/app 之前"
node tools/repro.ts FE-04 --overlay ch15/app --overlay ch16/app --overlay ch17/app
echo "-- 四個 overlay 疊在一起，13 條全部重跑"
node tools/repro.ts --overlay ch15/app --overlay ch16/app --overlay ch17/app --overlay ch18/app
