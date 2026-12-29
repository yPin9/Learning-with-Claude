#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p practice-d
echo "-- check.ts（起點，預期失敗）"
if node practice-d/check.ts practice-d/starter; then echo "起點不該通過"; exit 1; fi
echo "-- check.ts（解答）"; node practice-d/check.ts practice-d/solution
echo "-- teeth.ts"; node practice-d/teeth.ts
echo "-- speed.ts"; node practice-d/speed.ts
