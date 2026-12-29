#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch25
node tools/typecheck.ts ch25/app
node ch25/orders.ts
node ch25/signals.ts
node ch25/writes.ts
node ch25/exercise.ts
echo "-- FE-01 在 v1"
node tools/repro.ts FE-01
echo "-- 疊上 ch25/app"
node tools/repro.ts FE-01 --overlay ch25/app --expect-fixed
echo "-- 七個 overlay 疊在一起，13 條全部重跑"
node tools/typecheck.ts ch15/app ch16/app ch17/app ch18/app ch21/app ch22/app ch25/app
node tools/repro.ts --overlay ch15/app --overlay ch16/app --overlay ch17/app --overlay ch18/app --overlay ch21/app --overlay ch22/app --overlay ch25/app
