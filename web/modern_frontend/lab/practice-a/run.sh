#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p practice-a
echo "-- check.ts（起點，預期失敗）"
if node practice-a/check.ts practice-a/starter; then echo "起點不該通過"; exit 1; fi
echo "-- check.ts（第一版，預期失敗）"
if node practice-a/check.ts practice-a/naive; then echo "第一版不該通過"; exit 1; fi
echo "-- check.ts（解答）"; node practice-a/check.ts practice-a/solution
echo "-- count.ts"; node practice-a/count.ts
echo "-- teeth.ts"; node practice-a/teeth.ts
