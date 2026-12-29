#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "-- check.ts（起點，預期失敗）"
if node practice-b/check.ts practice-b/starter; then echo "起點不該通過"; exit 1; fi
echo "-- check.ts（解答）"; node practice-b/check.ts practice-b/solution
echo "-- usage.ts"; node practice-b/usage.ts
echo "-- adapter.ts"; node practice-b/adapter.ts
echo "-- teeth.ts"; node practice-b/teeth.ts
echo "-- diagnose.ts"; node practice-b/diagnose.ts
