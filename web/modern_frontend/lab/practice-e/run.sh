#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p practice-e
echo "-- base.ts"; node practice-e/base.ts
echo "-- check.ts（起點，預期失敗）"
if node practice-e/check.ts practice-e/starter --hurry; then echo "起點不該通過"; exit 1; fi
echo "-- check.ts（解答）"; node practice-e/check.ts practice-e/solution
echo "-- teeth.ts --quick"; node practice-e/teeth.ts --quick
