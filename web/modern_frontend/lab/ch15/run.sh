#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch15
node tools/typecheck.ts ch15/app
node ch15/updates.ts
node ch15/timing.ts
node ch15/notes.ts
echo "-- 修 FE-03 之前"
node tools/repro.ts FE-03
echo "-- 疊上 ch15/app 之後"
node tools/repro.ts FE-03 --overlay ch15/app --expect-fixed
