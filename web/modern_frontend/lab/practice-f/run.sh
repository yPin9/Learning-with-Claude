#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p practice-f
echo "-- check.ts（起點，預期失敗）"
if node practice-f/check.ts practice-f/starter; then echo "起點不該通過"; exit 1; fi
echo "-- check.ts（取向一：整頁水合）"; node practice-f/check.ts practice-f/hydrate
echo "-- teeth.ts（含取向二 enhance）"; node practice-f/teeth.ts --leaks
