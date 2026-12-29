#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "-- lens"; node ch06/lens.ts ch10
echo "-- guard.ts"; node ch10/guard.ts
echo "-- typecheck overlay"; node tools/typecheck.ts ch10/app
echo "-- compare.ts"; node ch10/compare.ts
echo "-- replies.ts"; node ch10/replies.ts
echo "-- policy.ts"; node ch10/policy.ts
echo "-- exercise.ts"; node ch10/exercise.ts
echo "-- size.ts"; node ch10/size.ts
echo "-- cost.ts"; node ch10/cost.ts
echo "-- FE-05 v1"; node tools/repro.ts FE-05 FE-06
echo "-- FE-05 ch10/app"; node tools/repro.ts FE-05 FE-06 --overlay ch10/app --expect-fixed
