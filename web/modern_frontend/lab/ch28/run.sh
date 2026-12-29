#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch28
node tools/typecheck.ts ch15/app ch16/app ch17/app ch18/app ch21/app ch22/app ch25/app ch26/app ch28/app
node ch28/contract.ts
node ch28/dates.ts
node ch28/search.ts
node ch28/others.ts
echo "-- 九個 overlay 疊在一起，13 條全部重跑"
node tools/repro.ts --overlay ch15/app --overlay ch16/app --overlay ch17/app --overlay ch18/app --overlay ch21/app --overlay ch22/app --overlay ch25/app --overlay ch26/app --overlay ch28/app
