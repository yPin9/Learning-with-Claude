#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export OUT="$(mktemp -d)"
trap 'rm -rf "$OUT"' EXIT
node node_modules/typescript/bin/tsc -p ch37
echo "-- 旅程與故障"; node node_modules/@playwright/test/cli.js test --config=ch37
echo "-- flaky.ts"; node ch37/flaky.ts
echo "-- extra.ts"; node ch37/extra.ts
