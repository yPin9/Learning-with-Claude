#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "-- typecheck"; node node_modules/typescript/bin/tsc -p ch11
echo "-- coverage.ts"; node ch11/coverage.ts
echo "-- options.ts"; node ch11/options.ts
echo "-- imports.ts"; node ch11/imports.ts
echo "-- resolve.ts"; node ch11/resolve.ts
echo "-- split.ts"; node ch11/split.ts
echo "-- js.ts"; node ch11/js.ts
echo "-- time.ts"; node ch11/time.ts
