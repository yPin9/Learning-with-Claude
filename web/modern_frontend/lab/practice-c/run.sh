#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p practice-c
echo "-- check.ts（起點，預期失敗）"
if node practice-c/check.ts practice-c/starter; then echo "起點不該通過"; exit 1; fi
echo "-- check.ts（解答）"; node practice-c/check.ts practice-c/solution
echo "-- check.ts --impl react"; node practice-c/check.ts --impl react
echo "-- compare.ts"; node practice-c/compare.ts
echo "-- teeth.ts"; node practice-c/teeth.ts
echo "-- board.ts"; node practice-c/board.ts practice-c/solution
