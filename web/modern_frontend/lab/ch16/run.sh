#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch16
node tools/typecheck.ts ch16/app
node ch16/inventory.ts
node ch16/reducer.ts
node ch16/state.ts
echo "-- FE-02，疊上 ch16/app 前後"
node tools/repro.ts FE-02
node tools/repro.ts FE-02 --overlay ch16/app --expect-fixed
echo "-- FE-07，這一章只判斷，還沒修"
node tools/repro.ts FE-07 --overlay ch16/app
