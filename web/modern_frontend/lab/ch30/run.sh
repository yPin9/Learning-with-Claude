#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch30
node ch30/ways.ts
node ch30/replay.ts
node ch30/apply.ts
node ch30/herd.ts
node ch30/board.ts
echo "-- FE-09，疊上 ch30/app"
node tools/repro.ts FE-09 --overlay ch30/app --expect-fixed
