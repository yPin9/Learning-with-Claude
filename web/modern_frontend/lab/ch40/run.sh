#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
S="ch15/app ch16/app ch17/app ch18/app ch21/app ch22/app ch25/app ch40/app"
node node_modules/typescript/bin/tsc -p ch40
node node_modules/typescript/bin/tsc -p ch40/worker
node tools/typecheck.ts $S
node ch40/lifecycle.ts
node ch40/strategies.ts
node ch40/offline.ts
node ch40/update.ts
node ch40/kill.ts
node ch40/facts.ts
echo "-- 八個 overlay 疊在一起，13 條全部重跑"
node tools/repro.ts ${S//ch/--overlay ch}
