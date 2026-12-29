#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch27
node ch27/types.ts
node tools/typecheck.ts ch15/app ch16/app ch17/app ch18/app ch21/app ch22/app ch27/app
node ch27/check.ts
node ch27/extra.ts
node ch27/date.ts
echo "-- FE-07，疊上 ch27/app 前後"
node tools/repro.ts FE-07
node tools/repro.ts FE-07 --overlay ch27/app --expect-fixed
