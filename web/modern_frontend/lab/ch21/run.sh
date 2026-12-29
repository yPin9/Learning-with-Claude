#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch21
node tools/typecheck.ts ch21/app
node ch21/reset.ts
node ch21/errors.ts
node ch21/twice.ts
node ch21/form.ts
echo "-- FE-08，疊上 ch21/app 之前"
node tools/repro.ts FE-08
echo "-- 五個 overlay 疊在一起，13 條全部重跑"
node tools/repro.ts --overlay ch15/app --overlay ch16/app --overlay ch17/app --overlay ch18/app --overlay ch21/app
