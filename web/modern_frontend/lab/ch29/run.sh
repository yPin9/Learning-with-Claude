#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch29
node tools/typecheck.ts ch15/app ch16/app ch17/app ch18/app ch21/app ch22/app ch29/app ch29/header
node ch29/where.ts
node ch29/matrix.ts
node ch29/recover.ts
node ch29/rows.ts
node ch29/blank.ts
echo "-- FE-06，疊上 ch29/app 前後"
node tools/repro.ts FE-06
node tools/repro.ts FE-06 --overlay ch29/app --expect-fixed
