#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch17
node tools/typecheck.ts ch17/app
node ch17/lint.ts
node ch17/effects.ts
node ch17/connections.ts
echo "-- FE-09，疊上 ch17/app 前後"
node tools/repro.ts FE-09
node tools/repro.ts FE-09 --overlay ch17/app --expect-fixed
